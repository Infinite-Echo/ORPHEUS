import rclpy
import rclpy.callback_groups
import rclpy.exceptions
import rclpy.executors
from rclpy.action import ActionClient
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String, UInt32, UInt8
import rclpy.time
from opennav_docking_msgs.action import DockRobot
import serial
import numpy as np
from sensor_msgs.msg import BatteryState
from orpheus_commander.battery_monitor import BatteryMonitor
from orpheus_commander.orpheus_navigator import OrpheusNavigator
import yaml
from orpheus_commander.station import Station
from orpheus_commander.uart_utils import *
import time
from std_msgs.msg import Empty
from nav2_msgs.action import NavigateThroughPoses, NavigateToPose

RED = [100, 0, 0]
ORANGE = [0, 0, 0]
YELLOW = [0, 0, 0]
GREEN = [0, 100, 0]
BLUE = [0, 0, 100]
CYAN = [0, 0xFF, 0xFD]
PURPLE = [100, 0, 100]

class FrontPanel(Node):
    ROBOT_STATUS_COLORS = {
        'IDLING': GREEN, #IDLING
        'REBOOTING': YELLOW, #REBOOTING
        'NAVIGATING': BLUE, #NAVIGATING
        'RECOVERING': CYAN, #RECOVERING
        'CHARGING': ORANGE, #CHARGING
        'ERROR': RED, #ERROR
        'MANUAL': PURPLE, #MANUAL
    }

    # ROBOT_STATUS_STRINGS = {
    #     'IDLING': GREEN,
    #     'REBOOTING': YELLOW,
    #     'NAVIGATING': BLUE,
    #     'RECOVERING': CYAN,
    #     'CHARGING': ORANGE,
    #     'ERROR': RED,
    #     'MANUAL': PURPLE,
    # }

    def __init__(self, navigator_node: OrpheusNavigator):
        super().__init__('front_panel_node')
        self.stations = {}
        self.init_params()
        self.stations = {}
        self.uart_tx_buffer = []
        self.front_panel_ready_flag = True
        self.navigator = navigator_node
        self.command_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.command_sub = self.create_subscription(String, '/commands', self.parse_command, 10, callback_group=self.command_cb_group)
        self.uart = serial.Serial(port=self.serial_port, baudrate=115200, parity=serial.PARITY_NONE, timeout=0.5)
        self.status_sub = self.create_subscription(UInt8, '/status', self.status_cb, 10, callback_group=self.command_cb_group)
        self.ip_sub = self.create_subscription(String, '/ip', self.ip_cb, 10, callback_group=self.command_cb_group)
        self.uart_timer = self.create_timer(0.5, self.read_uart, self.command_cb_group)
        # self.battery_monitor = BatteryMonitor(self, self.uart)
        uart_send_rgb(self.uart, 0, 0, 100, 0, 0) # Set Power LED
        self.get_logger().info('Front Panel Node Intialized')

    def ip_cb(self, msg: String):
        uart_send_ip(self.uart, msg.data)

    def status_cb(self, msg: String):
        color = self.ROBOT_STATUS_COLORS[msg.data]
        uart_send_status(self.uart, msg.data)
        uart_send_rgb(self.uart, 1, 0, color[0], color[1], color[2])

    def buzz(self, mode: np.uint8, value: np.uint8):
        uart_send_buzz(self.uart, mode, value)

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

    def parse_command(self, msg: String):
        line = msg.data
        command = ''
        if line.startswith('COME'):
            command = line.removeprefix('COME')
            command = int(command)
        elif line.startswith('TIME'):
            command = line.removeprefix('TIME').removesuffix('\x00')
            command = int(command)
        elif line.startswith('RETURN'):
            self.buzz(0,1)
            #send HOME command
        elif line.startswith('READY'):
            self.front_panel_ready_flag = True
        elif line.startswith('CLEAR'):
            self.error_flag = False
        else:
            self.get_logger().warn(f'Received Unknown Serial Message From Front Panel: "{line}"')

    def navigate_to_station(self, station_id: int = 0, duration: int = 30):
        if station_id == 0:
            self.home()
        else:
            if station_id in self.stations:
                self.get_logger().info(f'Sending navigation goal to Station {station_id}')
                self.cancel_task()
                self.navigator.goToPose(self.stations[station_id].get_pose(self))
                self.stay(duration)
            else:
                self.get_logger().warn(f'Requested station id "{station_id}" not in database')

    def home(self):
        self.cancel_task()
        dock_pose = PoseStamped()
        dock_pose.header.stamp = self.get_clock().now().to_msg()
        dock_pose.header.frame_id = "base_link"
        dock_pose.pose.position.x = 0.0
        dock_pose.pose.position.y = 0.0
        dock_pose.pose.position.z = 0.0
        dock_pose.pose.orientation.x = 0.0
        dock_pose.pose.orientation.y = 0.0
        dock_pose.pose.orientation.z = 0.0
        dock_pose.pose.orientation.w = 1.0
        self.navigator.dockRobot(dock_pose, dock_type="simple_dock")

    def stay(self, duration: int = 30):
        #probably should make it so that stay timer doesn't start until navigation is finished
        # May need to handle what happens if another timer is already active
        self.stay_timer = self.create_timer(duration*60, self.timer_finished)

    def destroy_stay_timer(self):
        try:
            result = self.destroy_timer(self.stay_timer)
            if not result:
                self.get_logger().warn('Failed to destroy stay timer')
        except:
            self.get_logger().warn('Failed to Destroy Stay Timer. No Stay Timer Exists.')

    def timer_finished(self):
        self.home()

    def init_params(self):
        self.declare_parameter('station_database_file', '')
        self.declare_parameter('serial_port', '/dev/ttyTHS1')
        self.station_database_file = self.get_parameter('station_database_file').get_parameter_value().string_value
        self.serial_port = self.get_parameter('serial_port').get_parameter_value().string_value
        self.init_stations()

    def init_stations(self):
        if self.station_database_file != '':
            try:
                with open(self.station_database_file, 'r') as file:
                    stations_yaml = yaml.load(file, Loader=yaml.FullLoader)
                    stations = stations_yaml['Stations']
                    for station in stations:
                        self.stations[station['id']] = Station(station['name'], station['id'], station['global_pose'])
            except FileNotFoundError:
                self.get_logger().warn(f'Unable to open file: "{self.station_database_file}". Does it exist?')
                return
            except PermissionError:
                self.get_logger().warn(f'Unable to open file: "{self.station_database_file}". Insufficient permissions.')
                return
            
    def cancel_task(self):
        self.navigator.cancelTask()
        self.destroy_stay_timer()


def main(args=None):
    rclpy.init(args=args)
    executor = rclpy.executors.MultiThreadedExecutor(4)
    navigator = OrpheusNavigator(node_name='orpheus_navigator')
    node = FrontPanel(navigator_node=navigator)
    executor.add_node(node)
    executor.spin()
    node.destroy_node()
    navigator.destroyNode()
    executor.shutdown()
    rclpy.shutdown()

if __name__ == '__main__':
    main()

