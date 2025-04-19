from rclpy.node import Node
import rclpy
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from sensor_msgs.msg import BatteryState
from flask import Flask, render_template, redirect, url_for, send_from_directory
from flask_socketio import SocketIO, emit
import threading
from std_srvs.srv import Empty
import base64

import os
from ament_index_python.packages import get_package_share_directory

template_dir = os.path.join(get_package_share_directory('orpheus_web_control'), 'templates')
static_dir = os.path.join(get_package_share_directory('orpheus_web_control'), 'static')
map_dir = os.path.join(get_package_share_directory('orpheus_bringup'), 'maps')
class OrpheusWebServer(Node):
    def __init__(self):
        super().__init__('orpheus_web_server')
        self.latest_status = 'INITIALIZING'
        self.latest_battery = 100
        self.current_map = 'capstone_room_apr16'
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
            
        @self.socketio.on('change_map')
        def send_image(data):
            map_name = data.get('map_name', 0)
            self.current_map = map_name

        @self.socketio.on('command')
        def handle_command(data):
            self.handle_button(data['command'])
        
        @self.socketio.on('connect')
        def handle_connect():
            self.socketio.emit('status', {'status': self.latest_status})
            self.socketio.emit('battery', {'percentage': self.latest_battery})
            self.send_map(self.current_map)

    def send_map(self, map_name):
        self.send_image('map_data', map_dir + f'/{map_name}' + f'/{map_name}.png')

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
