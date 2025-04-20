from rclpy.node import Node
import rclpy
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from sensor_msgs.msg import BatteryState
from flask import Flask, render_template, redirect, url_for, send_from_directory
from flask_socketio import SocketIO, emit
import threading
from std_srvs.srv import Empty
from PIL import Image, ImageDraw
import base64

import os
import yaml
from ament_index_python.packages import get_package_share_directory

template_dir = os.path.join(get_package_share_directory('orpheus_web_control'), 'templates')
static_dir = os.path.join(get_package_share_directory('orpheus_web_control'), 'static')
map_dir = os.path.join(get_package_share_directory('orpheus_bringup'), 'maps')
station_dir = os.path.join(get_package_share_directory('orpheus_bringup'), 'stations')
class OrpheusWebServer(Node):
    def __init__(self):
        super().__init__('orpheus_web_server')
        self.latest_status = 'INITIALIZING'
        self.latest_battery = 100
        self.current_map = 'capstone_room_apr16'
        self.current_station_file = 'capstone_room_apr16'
        self.app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
        self.socketio = SocketIO(self.app)
        self.cmd_pub = self.create_publisher(String, 'commands', 10)
        self.vel_pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.status_sub = self.create_subscription(String, 'status', self.status_cb, 10)
        self.batt_sub = self.create_subscription(BatteryState, 'battery_state', self.batt_cb, 10)

        @self.app.route('/')
        def index():
            return render_template('index.html')
        
        @self.app.route('/<path:filename>')
        def serve_static(filename):
            return send_from_directory(static_dir, filename)

        @self.socketio.on('joystick')
        def handle_joystick(data):
            linear = float(data.get('linear', 0))
            angular = float(data.get('angular', 0))
            self.publish_velocity(linear, angular)
            # self.get_logger().info(f'src = doorway_sim_apr17.png')
            # self.socketio.emit('image', {'src': f'doorway_sim_apr17.png'})

        @self.socketio.on('request_map')
        def send_image(data):
            map_name = data.get('map_name', 0)
            self.send_map(map_name=map_name)

        @self.socketio.on('request_station_file')
        def send_image(data):
            station_file_name = data.get('station_file_name', 0)
            self.send_station
            # Create transparent overlay
            # self.send_map(map_name=station_file_name)
            
        @self.socketio.on('change_map')
        def send_image(data):
            map_name = data.get('map_name', 0)
            self.current_map = map_name

        @self.socketio.on('command')
        def handle_command(data):
            self.handle_button(data['command'])
        
        @self.socketio.on('connect')
        def handle_connect():
            self.socketio.emit('init', {
                'status': self.latest_status,
                'battery_percentage': self.latest_battery,
                'current_map': self.current_map,
                'current_station_file': self.current_station_file,
                'map_list': self.get_map_list(),
                                        })
            self.socketio.emit('battery', {'percentage': self.latest_battery})
            self.send_map(self.current_map)

    def send_map(self, map_name):
        self.send_image('map_data', map_dir + f'/{map_name}' + f'/{map_name}.png')

    def send_station(self, station_file_name):
        map_yaml = os.path.join(map_dir, self.current_map, f'{self.current_map}.yaml')
        coordinates = self.get_station_coords()
        self.create_overlay_from_map_yaml(map_yaml, )

    def get_station_coords(self, station_file_name):
        station_file_path = os.path.join(map_dir, f'{self.current_map}', 'stations', f'{station_file_name}.yaml')

    def get_station_file_list_for_map(self, map_name: str):
        station_files = []
        for entry in os.scandir(os.path.join(map_dir, map_name, 'stations')):
            if entry.name.endswith('.yaml'):
                station_files.append(entry.name.removesuffix('.yaml'))
        return station_files
    
    def get_map_list(self):
        map_list = []
        for entry in os.scandir(map_dir):
            if entry.is_dir():
                if self.check_dir_for_map_files(entry.name, entry.path):
                    map_list.append(entry.name)
        return map_list
    
    def check_dir_for_map_files(self, map_name: str, path: str):
        if not os.path.exists(os.path.join(path, f'{map_name}.yaml')):
            return False
        elif not os.path.exists(os.path.join(path, f'{map_name}.png')):
            return False
        elif not os.path.exists(os.path.join(path, f'{map_name}.posegraph')):
            return False
        elif not os.path.exists(os.path.join(path, f'{map_name}.data')):
            return False
        else:
            return True

    def send_image(self, socket_cmd, image_path):
        with open(image_path, 'rb') as image_file:
            encoded = base64.b64encode(image_file.read()).decode('utf-8')
            emit(f'{socket_cmd}', {'data': encoded})

    def status_cb(self, status: String):
        # Display status on web page where placeholder is
        self.latest_status = status.data
        self.get_logger().debug(f'Received status: {self.latest_status}')
        self.socketio.emit('status', {'status': self.latest_status})

    def batt_cb(self, batt_state: BatteryState):
        if batt_state.percentage != self.latest_battery:
            self.latest_battery = batt_state.percentage
            batt_percentage = round(self.latest_battery * 100)
        # Update battery indicator on web page
        # self.get_logger().info(f'Battery: {batt_percentage}%')
            self.socketio.emit('battery', {'percentage': batt_percentage})

    def handle_button(self, cmd: str):
        self.get_logger().info(f'got {cmd}')
        if cmd.startswith('COME'):
            self.cmd_pub.publish(String(data=cmd))
            self.cmd_pub.publish(String(data='TIME5'))
        elif cmd.startswith('STAY'):
            self.cmd_pub.publish(String(data=f'TIME{int(cmd.removeprefix("STAY"))}'))
        elif cmd == 'HOME':
            self.cmd_pub.publish(String(data=f'RETURN'))
        elif cmd == 'LOCALIZE':
            self.cmd_pub.publish(String(data=f'LOCALIZE'))
        elif cmd.startswith('STATION'):
            self.cmd_pub.publish(String(data=cmd))
        elif cmd.startswith('LOAD'):
            self.cmd_pub.publish(String(data='LOAD'))

    def display_confirm_screen(self):
        self.socketio.emit('show_confirm', {})

    def publish_command(self, cmd):
        msg = String()
        msg.data = cmd
        self.cmd_pub.publish(msg)

    def publish_velocity(self, linear_x, angular_z):
        msg = Twist()
        msg.linear.x = linear_x
        msg.angular.z = angular_z
        self.vel_pub.publish(msg)

    def start_server(self):
        self.get_logger().info('Starting web server on http://localhost:8000')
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
        print(f"Overlay saved as {output_png}")

def main(args=None):
    rclpy.init(args=args)
    node = OrpheusWebServer()
    node.start_server()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info('Shutting down')
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
