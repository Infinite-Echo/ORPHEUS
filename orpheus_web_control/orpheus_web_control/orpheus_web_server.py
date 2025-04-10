from rclpy.node import Node
import rclpy
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from sensor_msgs.msg import BatteryState
from flask import Flask, render_template, redirect, url_for
from flask_socketio import SocketIO, emit
import threading

import os
from ament_index_python.packages import get_package_share_directory

template_dir = os.path.join(get_package_share_directory('orpheus_web_control'), 'templates')
static_dir = os.path.join(get_package_share_directory('orpheus_web_control'), 'static')
class OrpheusWebServer(Node):
    def __init__(self):
        super().__init__('orpheus_web_server')
        self.lastest_status = 'INITIALIZING'
        self.latest_battery = 100
        self.app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
        self.socketio = SocketIO(self.app)
        self.cmd_pub = self.create_publisher(String, 'web_commands', 10)
        self.vel_pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.status_sub = self.create_subscription(String, 'status', self.status_cb, 10)
        self.batt_sub = self.create_subscription(BatteryState, 'battery_state', self.batt_cb, 10)

        @self.app.route('/')
        def index():
            return render_template('index.html')

        @self.socketio.on('joystick')
        def handle_joystick(data):
            linear = float(data.get('linear', 0))
            angular = float(data.get('angular', 0))
            self.publish_velocity(linear, angular)

        @self.socketio.on('command')
        def handle_command(data):
            self.handle_button(data['command'])
        
        @self.socketio.on('connect')
        def handle_connect():
            self.socketio.emit('status', {'status': self.lastest_status})
            self.socketio.emit('battery', {'percentage': self.latest_battery})

    def status_cb(self, status: String):
        # Display status on web page where placeholder is
        self.lastest_status = status.data
        self.get_logger().info(f'Received status: {self.lastest_status}')
        self.socketio.emit('status', {'status': self.lastest_status})

    def batt_cb(self, batt_state: BatteryState):
        self.latest_battery = batt_state.percentage
        batt_percentage = round(self.latest_battery * 100)
        # Update battery indicator on web page
        self.get_logger().info(f'Battery: {batt_percentage}%')
        self.socketio.emit('battery', {'percentage': batt_percentage})

    def handle_button(self, cmd):
        self.get_logger().info(f'got {cmd}')
        if cmd == 'come':
            self.get_logger().info('Got COME')
            # Display buttons 1–5 on frontend
            self.socketio.emit('show_buttons', {'buttons': [1, 2, 3, 4, 5]})
        elif cmd == 'stay':
            self.get_logger().info('Got STAY')
            # Display timer input
            self.socketio.emit('show_timer_input', {})
        elif cmd == 'return':
            self.get_logger().info('Got RETURN')
            # Display confirmation screen
            self.display_confirm_screen()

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
                                                                                      'log_output': False})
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
