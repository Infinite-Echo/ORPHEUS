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
from smbus2 import SMBus
import numpy as np
from sensor_msgs.msg import BatteryState
from orpheus_commander.battery_monitor import BatteryMonitor
from orpheus_commander.orpheus_navigator import OrpheusNavigator
import yaml
from orpheus_commander.station import Station
import time
from std_msgs.msg import Empty

RED = 0xf800
ORANGE = 0xfc60
YELLOW = 0xffe0
GREEN = 0x07e0
BLUE = 0x001f
CYAN = 0x079f
PURPLE = 0xd01f

class FrontPanel(Node):
    ROBOT_STATUS = {
        0 : GREEN, #IDLING
        1 : YELLOW, #REBOOTING
        2 : BLUE, #NAVIGATING
        3 : CYAN, #RECOVERING
        4 : ORANGE, #CHARGING
        5 : RED, #ERROR
        6 : PURPLE, #MANUAL
    }

    def __init__(self, navigator_node: OrpheusNavigator):
        super().__init__('front_panel_node')
        self.stations = {}
        self.init_params()
        self.navigator = navigator_node
        self.uart_tx_buffer = []
        self.front_panel_ready_flag = True
        self.command_pub = self.create_publisher(String, '/commands', 10)
        self.uart = serial.Serial(port="/dev/ttyTHS1", baudrate=115200, parity=serial.PARITY_NONE, timeout=0.5)
        self.docking_server_cb_group = rclpy.callback_groups.ReentrantCallbackGroup()
        self.status_sub = self.create_subscription(UInt8, '/status', self.status_cb, 10)
        self.ip_sub = self.create_subscription(UInt32, '/ip', self.ip_cb, 10)
        self.test_sub = self.create_subscription(Empty, 'test_dock', self.test_cb, 10, callback_group=self.docking_server_cb_group)
        self.uart_timer = self.create_timer(0.5, self.read_uart)
        self.battery_monitor = BatteryMonitor(self, self.uart)
        # self.docking_client = ActionClient(self, DockRobot, 'dock_robot', callback_group=self.docking_server_cb_group)
        self.stations = {}
        self.get_logger().info('Front Panel Node Intialized')
        self.ip_cb(None)
        self.status_cb(None)
        # data = b'WIFI' + bytes([3]) + b'\r'
        # self.uart.write(data)
        time.sleep(1)
        data = b'WIFI' + bytes([3]) + b'\r'
        self.uart.write(data)
        time.sleep(2)
        data = b'WIFI' + bytes([2]) + b'\r'
        self.uart.write(data)
        time.sleep(1)
        self.get_logger().info('sending')
        data = b'WIFI' + bytes([1]) + b'\r'
        self.uart.write(data)
        # data = b'STATUS' + b'TESTING' + b'\r'
        # self.uart.write(data)
        # data = b'IP' + bytes([5]) + bytes([174]) + b'\r'
        # data = b'WIFI' + bytes([0]) + b'\r'
        # # data = b'STATUS' + b'AMOGUS=GOD' + b'\r'
        # data = b'BUZZ' + bytes([1]) + bytes([1]) + b'\r'
        # data = b'BATT' + bytes([50]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # data = b'IP' + bytes([1]) + bytes([174]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)

        # data = b'TIME' + bytes([0]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # data = b'BATT' + bytes([100]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # data = b'IP' + bytes([1]) + bytes([174]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # data = b'RGB' + bytes([2]) + bytes([1]) + bytes([255]) + bytes([255]) + bytes([0]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # # time.sleep(5)
        # data = b'RGB' + bytes([1]) + bytes([1]) + bytes([0]) + bytes([255]) + bytes([255]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # time.sleep(5)
        # data = b'RGB' + bytes([2]) + bytes([1]) + bytes([255]) + bytes([0]) + bytes([0]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # data = b'RGB' + bytes([1]) + bytes([1]) + bytes([0]) + bytes([255]) + bytes([0]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)
        # data = b'TIME' + bytes([42]) + b'\r'
        # self.get_logger().info(f'Sending: {data.hex()}')
        # self.uart.write(data)

    def test_cb(self, msg):
        self.get_logger().info(f'Trying to dock')
        self.navigator.cancelTask()
        self.home()

    def ip_cb(self, msg: UInt32):
        data = b'IP' + bytes([1]) + bytes([174]) + b'\r'
        self.uart.write(data)

    def status_cb(self, msg: UInt8):
        data = b'STATUS' + b'DEMO' + b'\r'
        self.uart.write(data)
        # self.RGB(1, 1, self.ROBOT_STATUS[msg.data])

    def buzz(self, mode: np.uint8, value: np.uint8):
        data = f"BUZ{mode}{value}"
        # self.uart.write(data.encode('ascii'))

    def RGB(self, LED_num: np.uint8, mode: np.uint8, red: np.uint8, green: np.uint8, blue: np.uint8):
        '''
        LED_num: uint8
            0 - Status LED 1
            1 - Status LED 2
        mode: uint8
            0 - Static LED
            1 - Blinking LED
            2 - Strobing LED
        value:
            RED: 000-255
            GREEN: 000-255
            BLUE: 000-255
        '''
        pass
        # self.uart.write(f"RGB{LED_num}{mode}{red}{green}{blue}")

    def read_uart(self):
        try:
            if self.uart.in_waiting >= 1:
                data = self.uart.readlines()
                self.parse_lines(data)
        except Exception as err:
            self.get_logger().warn(f'Failed to Read UART: Unexpected {err=}, {type(err)=}')
            
    def parse_lines(self, data: list):
        for line in data:
            self.get_logger().info(f'Received: {line}')
            line = line.decode('ascii')
            self.get_logger().info(f'Decoded: {line}')
            command = ''
            if line.startswith('COME'):
                command = line.removeprefix('COME')
                command = int(command)
            elif line.startswith('TIME'):
                command = line.removeprefix('TIME').removesuffix('\x00')
                command = int(command)
            elif line.startswith('RETURN'):
                self.buzz(0,1)
                pass
                #send HOME command
            elif line.startswith('READY'):
                self.front_panel_ready_flag = True
            else:
                self.get_logger().warn(f'Received Unknown Serial Message From Front Panel: "{line}"')
        self.get_logger().debug(f'command: {command}')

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
        # self.cancel_task()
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
        result = self.destroy_timer(self.stay_timer)
        if not result:
            self.get_logger().warn('Failed to destroy stay timer')

    def timer_finished(self):
        self.home()

    def init_params(self):
        self.declare_parameter('station_database_file', '')
        self.station_database_file = self.get_parameter('station_database_file').get_parameter_value().string_value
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

