# RCLPY
import rclpy
import rclpy.executors
import rclpy.exceptions
import rclpy.callback_groups
from rclpy import Parameter
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.task import Future

# ROS MESSAGES
from std_msgs.msg import String, UInt32, UInt8
from sensor_msgs.msg import BatteryState
from geometry_msgs.msg import Twist, PoseStamped, Pose2D, PoseWithCovarianceStamped, PoseWithCovariance
from std_srvs.srv import Empty as EmptySrv
from std_srvs.srv import SetBool
from nav2_msgs.srv import ManageLifecycleNodes
from slam_toolbox.srv import DeserializePoseGraph

# CUSTOM MODULES
from orpheus_commander.battery_monitor import BatteryMonitor
from orpheus_commander.orpheus_navigator import OrpheusNavigator, TaskResult
from orpheus_commander.station import StationManager
from orpheus_commander.status import StatusManager

# UTILS
from orpheus_commander.uart_utils import *
from transforms3d.euler import quat2euler
import Jetson.GPIO as GPIO
import serial
import numpy as np
import yaml
import base64
import os
from ament_index_python.packages import get_package_share_directory
from PIL import Image, ImageDraw
import threading
from enum import Enum
import subprocess
import json
import re

# WEB
from flask import Flask, render_template, redirect, url_for, send_from_directory
from flask_socketio import SocketIO, emit

RIGHT_BUMPSTOP_PIN = 29
LEFT_BUMPSTOP_PIN = 31
BACK_BUMPSTOP_PIN = 33

class TaskID(Enum):
    IDLE = 0
    NAV_TO_POSE = 1
    DOCK = 2
    UNDOCK = 3

class Orchestrator(Node):
    def __init__(self, navigator_node: OrpheusNavigator):
        super().__init__('orchestrator_node')
        self.stations = {}
        self.init_params()
        self.static_dir = os.path.join(get_package_share_directory('orpheus_commander'), 'static')
        self.template_dir = os.path.join(get_package_share_directory('orpheus_commander'), 'templates')
        self.uart_tx_buffer = []
        self.front_panel_ready_flag = True
        self.last_known_pose = PoseWithCovarianceStamped()
        self.navigator = navigator_node
        GPIO.setmode(GPIO.BOARD)  # BCM pin-numbering scheme
        GPIO.setup(RIGHT_BUMPSTOP_PIN, GPIO.IN)
        GPIO.setup(LEFT_BUMPSTOP_PIN, GPIO.IN)
        GPIO.setup(BACK_BUMPSTOP_PIN, GPIO.IN)
        self.app = Flask(__name__, template_folder=self.template_dir, static_folder=self.static_dir)
        self.socketio = SocketIO(self.app)
        self.uart = serial.Serial(port=self.serial_port, baudrate=115200, parity=serial.PARITY_NONE, timeout=0.5)
        self.status_manager = StatusManager(self, self.socketio, self.uart)
        self.station_manager = StationManager(self)
        self.pose_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.pose_sub = self.create_subscription(PoseWithCovarianceStamped, '/pose', self.pose_cb, 10, callback_group=self.pose_cb_group)
        self.battery_monitor = BatteryMonitor(self, self.uart, self.socketio)
        self.enable_motors_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.enable_motors_client = self.create_client(SetBool, '/enable_motors', 
                                                        callback_group=self.enable_motors_cb_group)
        self.command_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup() # This may need to be reentrant for front panel
        self.manage_nav_lifecycle_client = self.create_client(ManageLifecycleNodes, '/lifecycle_manager_navigation/manage_nodes', 
                                                              callback_group=self.command_cb_group)
        self.command_sub = self.create_subscription(String, '/commands', self.parse_command, 10, callback_group=self.command_cb_group)
        self.ip_sub = self.create_subscription(String, '/ip', self.ip_cb, 10, callback_group=self.command_cb_group)
        self.web_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.vel_pub = self.create_publisher(Twist, 'cmd_vel', 10, callback_group=self.web_cb_group)
        self.uart_timer = self.create_timer(0.5, self.read_uart, self.command_cb_group)
        self.stats_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.stats_timer = self.create_timer(0.5, self.stats_cb, self.stats_cb_group)
        self.last_time_sent = 0
        self.prev_bumpstop_values = self.get_bumpstop_values()
        uart_send_rgb(self.uart, 0, 0, 100, 0, 0) # Set Power LED
        uart_send_ip(self.uart, self.get_ip_from_interface_ip_cmd('tailscale0'))
        self.get_logger().info('Orchestrator Node Intialized')

        @self.app.route('/')
        def index():
            return render_template('index.html')
            
        @self.app.route('/<path:filename>')
        def serve_static(filename):
            return send_from_directory(self.static_dir, filename)

        @self.socketio.on('joystick')
        def handle_joystick(data):
            linear = float(data.get('linear', 0))
            angular = float(data.get('angular', 0))
            self.publish_velocity(linear, angular)
            self.status_manager.set_status('MANUAL')

        @self.socketio.on('request_map')
        def send_image(data):
            map_name = data.get('map_name', 0)
            self.send_map(map_name=map_name)

        @self.socketio.on('request_station')
        def send_image(data):
            station_file_name = data.get('station_file_name', 0)
            self.send_station(station_file_name)
            # Create transparent overlay
            # self.send_map(map_name=station_file_name)
            
        @self.socketio.on('change_map')
        def send_image(data):
            map_name = data.get('map_name', 0)
            self.station_manager.change_map(map_name)
            
        @self.socketio.on('update_station_list')
        def update_station_list(data):
            map_name = data.get('map_name', 0)
            self.socketio.emit('update_station_list', {
                '_key': 'station_file_list',
                '_value': self.station_manager.get_station_file_list_for_map(map_name)
            })

        @self.socketio.on('command')
        def handle_command(data):
            self.handle_button(data['command'])
        
        @self.socketio.on('connect')
        def handle_connect():
            self.socketio.emit('init', {
                'status': self.status_manager.get_status(),
                'current_map': self.station_manager.get_map_name(),
                'current_station_file': self.station_manager.get_station_database_name(),
                'map_list': self.station_manager.get_map_list(),
                'station_file_list': self.station_manager.get_station_file_list_for_map(self.station_manager.get_map_name()),
                                        })
            self.send_map(self.station_manager.get_map_name())
            self.battery_monitor.emit_battery_percentage()
            self.status_manager.emit_status()

    def gpio_cb(self):
        # self.get_logger().info(f'Channel {channel} is {GPIO.input(channel)}')
        values = self.get_bumpstop_values()
        motor_req = SetBool.Request()
        nav_req = ManageLifecycleNodes.Request()
        if self.prev_bumpstop_values != values:
            self.prev_bumpstop_values = values
            if 1 in values:
                # STOP SYSTEM
                motor_req.data = False
                nav_req.command = ManageLifecycleNodes.Request.PAUSE
                # self.enable_motors_client.call_async(motor_req)
                self.status_manager.set_status('COLLISION DETECTED', update_now=True)
                result_future = self.manage_nav_lifecycle_client.call_async(nav_req)
                while not result_future:
                    pass
                uart_send_error(self.uart, 1)
            else:
                # ALL CLEAR
                motor_req.data = True
                nav_req.command = ManageLifecycleNodes.Request.RESUME
                self.enable_motors_client.call_async(motor_req)
                self.status_manager.set_status('RESTARTING NAV', update_now=True)
                result_future = self.manage_nav_lifecycle_client.call_async(nav_req)
                while not result_future:
                    pass
                self.status_manager.set_status('IDLE', update_now=True)
                uart_send_error(self.uart, 0)

    def get_bumpstop_values(self):
        values = []
        values.append(GPIO.input(RIGHT_BUMPSTOP_PIN))
        values.append(GPIO.input(LEFT_BUMPSTOP_PIN))
        values.append(GPIO.input(BACK_BUMPSTOP_PIN))
        return values 
    
    def get_remaining_stay_time(self):
        try:
            stay_timer = self.stay_timer
            time_left = stay_timer.time_until_next_call() #returns time left in nanoseconds
            time_left = int(np.floor(time_left / (6e10))) #convert to minutes
            self.get_logger().debug(f'Time Left: {time_left}')
            return time_left + 1
        except:
            return 0
        
    def send_remaining_stay_time(self):
        time_remaining = self.get_remaining_stay_time()
        if time_remaining != self.last_time_sent:
            self.last_time_sent = time_remaining
            uart_send_time(self.uart, self.last_time_sent)

    def stats_cb(self):
        self.gpio_cb()
        uart_send_wifi(self.uart, self.get_wifi_bars())
        self.send_remaining_stay_time()

    def ip_cb(self, msg: String):
        uart_send_ip(self.uart, msg.data)
        pass

    def pose_cb(self, msg: PoseWithCovarianceStamped):
        self.last_known_pose = msg

    def buzz(self, mode: np.uint8, value: np.uint8):
        uart_send_buzz(self.uart, mode, value)
        pass

    def RGB(self, LED_num: np.uint8, mode: np.uint8, red: np.uint8, green: np.uint8, blue: np.uint8):
        '''
        LED_num: uint8
            0 - Power LED
            1 - Status LED 1
            2 - Status LED 2
        mode: uint8
            0 - Static LED
            1 - Blinking LED
            2 - Strobing LED
        value:
            RED: 000-255
            GREEN: 000-255
            BLUE: 000-255
        '''
        uart_send_rgb(self.uart, LED_num, mode, red, green, blue)
        pass

    def read_uart(self):
        try:
            if self.uart.in_waiting >= 1:
                data = self.uart.readlines()
                self.parse_lines(data)
        except Exception as err:
            self.get_logger().warn(f'Failed to Read UART: Unexpected {err=}, {type(err)=}')
            
    def parse_lines(self, data: list):
        for line in data:
            self.get_logger().debug(f'Received: {line}')
            msg = String(data=line.decode('ascii'))
            self.parse_command(msg=msg)

    def handle_button(self, cmd: str):
        self.get_logger().debug(f'got {cmd}')
        if cmd.startswith('COME'):
            self.parse_command(String(data=cmd))
            self.parse_command(String(data='TIME5'))
        elif cmd.startswith('STAY'):
            self.parse_command(String(data=f'TIME{int(cmd.removeprefix("STAY"))}'))
        elif cmd == 'HOME':
            self.parse_command(String(data=f'RETURN'))
        else:
            self.parse_command(String(data=f'{cmd}'))

    def parse_command(self, msg: String):
        line = msg.data
        command = ''
        self.get_logger().debug(f'Got Command: {line}')
        if line.startswith('COME'):
            command = line.removeprefix('COME')
            command = int(command)
            self.navigate_to_station(command)
        elif line.startswith('TIME'):
            command = line.removeprefix('TIME').removesuffix('\x00')
            command = int(command)
            self.stay(command)
        elif line.startswith('RETURN'):
            self.buzz(0,1)
            self.home()
            #send HOME command
        elif line.startswith('CANCEL'):
            self.cancel_task()
        elif line.startswith('READY'):
            self.front_panel_ready_flag = True
        elif line.startswith('CLEAR'):
            self.error_flag = False
        elif line.startswith('LOCALIZE'):
            self.station_manager.localize()
        elif line.startswith('STATUS'):
            self.status_manager.set_status(line.removeprefix('STATUS'))
        elif line.startswith('CREATESTATION'):
            self.station_manager.create_station_at_pose(self.last_known_pose,
                                                        station_id=int(line.removeprefix('CREATESTATION')))
        elif line.startswith('SAVESTATIONS'):
            self.station_manager.write_stations_to_file(line.removeprefix('SAVESTATIONS'))
        elif line.startswith('LOAD'):
            self.station_manager.load_map()
            self.get_logger().debug('Loaded map test')
        else:
            self.get_logger().warn(f'Received Unknown Serial Message From Front Panel: "{line}"')

    def navigate_to_station(self, station_id: int = 0, duration: int = 30):
        if station_id == 0:
            self.home()
        elif int(station_id) in self.station_manager.get_stations():
            self.cancel_task()
            if self.undock() != TaskResult.SUCCEEDED:
                self.dock()
                self.get_logger().error(f'Undocking did not succeed')
                return
            else:
                self.get_logger().info(f'Sending navigation goal to Station {station_id}')
                if self.navigator.goToPose(self.station_manager.get_station_pose_from_id(station_id)):
                    self.get_logger().info(f'Request Accepted. Beginning Navigation to Station {station_id}...')
                    result = self.wait_for_task()
                    self.get_logger().info(f'Result: {result}')
                    if result == TaskResult.SUCCEEDED:
                        self.stay(duration)
        else:
            self.get_logger().warn(f'Requested station id "{station_id}" not in database')

    def wait_for_task(self):
        while not self.navigator.isTaskComplete():
            pass
        result = self.navigator.getResult()
        return result
    
    def undock(self):
        try:
            if self.battery_monitor.is_docked:
                self.status_manager.set_status('UNDOCKING', update_now=True)
                self.navigator.undockRobot('simple_dock')
                result = self.wait_for_task()
                return result
            else:
                return TaskResult.SUCCEEDED
        except:
            return TaskResult.SUCCEEDED

    def dock(self):
        try:
            if not self.battery_monitor.is_docked:
                dock_pose = self.station_manager.get_station_pose_from_id(0)
                self.navigator.dockRobot(dock_pose, dock_type="simple_dock")
                self.status_manager.set_status('DOCKING', update_now=True)
                result = self.wait_for_task()
                return result
            else:
                return TaskResult.SUCCEEDED
        except:
            return TaskResult.SUCCEEDED

    def home(self):
        self.cancel_task()
        result = self.dock()
        if result == TaskResult.SUCCEEDED:
            self.status_manager.set_status('CHARGING', update_now=True)
        elif result == TaskResult.FAILED:
            self.status_manager.set_status('DOCK FAILED', update_now=True)
        elif result == TaskResult.CANCELED:
            self.status_manager.set_status('CANCELED', update_now=True)

    def stay(self, duration: int = 30):
        #probably should make it so that stay timer doesn't start until navigation is finished
        # May need to handle what happens if another timer is already active
        self.destroy_stay_timer()
        self.stay_timer = self.create_timer(float(duration*60), self.timer_finished)
        self.send_remaining_stay_time()

    def destroy_stay_timer(self):
        try:
            result = self.destroy_timer(self.stay_timer)
            if not result:
                self.get_logger().error('Failed to destroy stay timer')
        except:
            self.get_logger().warn('Failed to Destroy Stay Timer. No Stay Timer Exists.')

    def timer_finished(self):
        self.home()

    def init_params(self):
        self.declare_parameter('serial_port', 'None')
        self.serial_port = self.get_parameter('serial_port').get_parameter_value().string_value
        if self.serial_port == 'None':
            self.serial_port = None
            
    def cancel_task(self):
        self.navigator.cancelTask()
        self.wait_for_task()
        self.destroy_stay_timer()

    def send_map(self, map_name):
        if map_name != '':
            path = os.path.join(self.station_manager.get_map_dir(), map_name, f'{map_name}.png')
        else:
            path = os.path.join(self.station_manager.get_map_dir(), 'empty', f'empty.png')
        self.get_logger().info(f'Path: {path}')
        self.send_image('map_data', path)

    def send_station(self, station_file_name):
        station_coords = self.station_manager.get_station_coords(station_file_name)
        overlay_path = os.path.join(
            self.station_manager.get_map_dir(),
            self.station_manager.get_map_name(),
            'stations',
            'station_overlay.png'
        )
        self.create_overlay_from_map_yaml(
            self.station_manager.get_map_file() + '.yaml',
            station_coords,
            overlay_path
        )
        self.send_image('station_overlay_data', overlay_path)
    
    def send_image(self, socket_cmd, image_path):
        with open(image_path, 'rb') as image_file:
            encoded = base64.b64encode(image_file.read()).decode('utf-8')
            emit(f'{socket_cmd}', {'data': encoded})

    def display_confirm_screen(self):
        self.socketio.emit('show_confirm', {})

    def publish_velocity(self, linear_x, angular_z):
        msg = Twist()
        msg.linear.x = linear_x
        msg.angular.z = angular_z
        self.vel_pub.publish(msg)

    def start_server(self):
        self.get_logger().info('Starting web server...')
        thread = threading.Thread(target=self.socketio.run, args=(self.app,), kwargs={'host': '0.0.0.0', 'port': 5000, 'debug': False,
                                                                                      'log_output': False, 'allow_unsafe_werkzeug': True})
        thread.daemon = True
        thread.start()

    def create_overlay_from_map_yaml(self, yaml_file, coordinates, output_png, radius=5, dot_colors=None):
        """
        Creates a transparent PNG overlay with colored dots placed at given 2D world coordinates
        corresponding to a nav2 map. The overlay image will have the same size as the map image.
        Up to 6 coordinates are supported.

        Parameters:
            yaml_file (str): Path to the nav2 map YAML file.
            coordinates (list of tuple): List of (x, y) coordinates in world units. Only up to 6 coordinates allowed.
            output_png (str): Path to save the transparent PNG.
            radius (int): Radius in pixels for each dot (default is 5).
            dot_colors (list of tuple): List of RGBA colors for each dot. This list must have the same length as
                the coordinates list if provided. If not provided, the following defaults will be used in order:
                    1. (255, 0, 0, 255)    - Red
                    2. (0, 255, 0, 255)    - Green
                    3. (0, 0, 255, 255)    - Blue
                    4. (255, 255, 0, 255)  - Yellow
                    5. (0, 255, 255, 255)  - Cyan
                    6. (255, 0, 255, 255)  - Magenta

        The nav2 YAML file must include at least the following keys:
            - image: Path to the map image (relative or absolute).
            - resolution: The map resolution in meters per pixel.
            - origin: A list [origin_x, origin_y, yaw] with the world coordinate of the map origin.
        
        Note:
            This function assumes the map has no rotation (i.e. yaw == 0). For maps with rotation,
            a rotation transformation would be needed.
        """
        # Check that no more than 6 coordinates are provided
        if len(coordinates) > 6:
            raise ValueError("A maximum of 6 coordinates is supported, but {} were provided.".format(len(coordinates)))
        
        # Define default colors for up to 6 dots if no custom colors are provided
        default_colors = [
            (255, 0, 0, 255),    # Red
            (0, 255, 0, 255),    # Green
            (0, 0, 255, 255),    # Blue
            (255, 255, 0, 255),  # Yellow
            (0, 255, 255, 255),  # Cyan
            (255, 0, 255, 255)   # Magenta
        ]
        
        # Use default dot colors if none are provided; otherwise, validate the custom list
        if dot_colors is not None:
            if len(dot_colors) != len(coordinates):
                raise ValueError("The dot_colors list must match the number of coordinates provided.")
        else:
            dot_colors = default_colors[:len(coordinates)]
        
        # Load YAML metadata
        with open(yaml_file, 'r') as f:
            map_metadata = yaml.safe_load(f)
        
        # Extract required map parameters
        try:
            map_image_rel_path = map_metadata['image']
            resolution = float(map_metadata['resolution'])
            origin = map_metadata['origin']  # Typically [origin_x, origin_y, yaw]
            origin_x, origin_y = float(origin[0]), float(origin[1])
        except KeyError as e:
            raise KeyError(f"Missing required key in YAML: {e}")

        # Resolve the map image path relative to the YAML file directory
        yaml_dir = os.path.dirname(os.path.abspath(yaml_file))
        map_image_path = os.path.join(yaml_dir, map_image_rel_path)

        # Load the map image and obtain its dimensions
        try:
            base_image = Image.open(map_image_path)
        except Exception as e:
            raise IOError(f"Could not open map image from path {map_image_path}: {e}")
        
        width, height = base_image.size

        # Create a new transparent image (RGBA) that matches the base map size
        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Process each coordinate with its corresponding color.
        # World-to-pixel conversion:
        #   pixel_x = (world_x - origin_x) / resolution
        #   pixel_y = height - ((world_y - origin_y) / resolution)
        # (The y coordinate is inverted because PIL images have (0,0) at the top-left.)
        for (world_coord, color) in zip(coordinates, dot_colors):
            world_x, world_y = world_coord
            pixel_x = (world_x - origin_x) / resolution
            pixel_y = height - ((world_y - origin_y) / resolution)

            pixel_x = int(round(pixel_x))
            pixel_y = int(round(pixel_y))

            bbox = [pixel_x - radius, pixel_y - radius,
                    pixel_x + radius, pixel_y + radius]
            draw.ellipse(bbox, fill=color)
        
        # Save the overlay as a transparent PNG file.
        overlay.save(output_png)
        self.get_logger().info(f"Overlay saved as {output_png}")
        
    def get_ip_from_interface_ip_cmd(self, interface):
        try:
            output = subprocess.check_output(["ip", "addr", "show", interface], text=True)
            match = re.search(r'inet (\d+\.\d+\.\d+\.\d+)/', output)
            if match:
                return match.group(1)
        except subprocess.CalledProcessError:
            self.get_logger().warn(f"Interface {interface} not found or no IP assigned.")
        return None
        
    def get_signal_strength_iw(self, interface="wlP1p1s0"):
        try:
            output = subprocess.check_output(["iw", interface, "link"], text=True)
            match = re.search(r"signal: (-?\d+) dBm", output)
            if match:
                return int(match.group(1))
        except subprocess.CalledProcessError:
            self.get_logger().warn("Failed to get signal strength")
        return None
    
    def get_wifi_bars(self):
        try:
            signal_strength = self.get_signal_strength_iw()
            wifi_bars = 0
            if signal_strength > -60:
                wifi_bars = 3
            elif signal_strength > -80:
                wifi_bars = 2
            elif signal_strength > -100:
                wifi_bars = 1
            else:
                wifi_bars = 0
            return wifi_bars
        except: 
            return 0

def main(args=None):
    rclpy.init(args=args)
    executor = rclpy.executors.MultiThreadedExecutor(4)
    navigator = OrpheusNavigator(node_name='orpheus_navigator')
    node = Orchestrator(navigator_node=navigator)
    executor.add_node(node)
    node.start_server()
    executor.spin()
    node.destroy_node()
    navigator.destroyNode()
    GPIO.cleanup(RIGHT_BUMPSTOP_PIN, LEFT_BUMPSTOP_PIN, BACK_BUMPSTOP_PIN)
    executor.shutdown()
    rclpy.shutdown()

if __name__ == '__main__':
    main()