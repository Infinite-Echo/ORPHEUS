import rclpy
import rclpy.exceptions
import rclpy.executors
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String, UInt32, UInt8
import rclpy.time
from nav2_simple_commander.robot_navigator import BasicNavigator
import serial
from smbus2 import SMBus
import numpy as np
from sensor_msgs.msg import BatteryState
from orpheus_commander.battery_monitor import BatteryMonitor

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

    def __init__(self):
        super().__init__('front_panel_node')
        self.command_pub = self.create_publisher(String, '/commands', 10)
        self.uart = serial.Serial(port="/dev/ttyTHS1", baudrate=115200, parity=serial.PARITY_NONE, timeout=0.5)
        self.status_sub = self.create_subscription(UInt8, '/status', self.status_cb, 10)
        self.ip_sub = self.create_subscription(UInt32, '/ip', self.ip_cb, 10)
        self.uart_timer = self.create_timer(0.5, self.read_uart)
        self.battery_monitor = BatteryMonitor(self, self.uart)
        self.get_logger().info('Node Started')

    def ip_cb(self, msg: UInt32):
        self.uart.write(f"IP{msg.data}")

    def status_cb(self, msg: UInt8):
        self.uart.write(f"STATUS{msg.data}")
        self.RGB(1, 1, self.ROBOT_STATUS[msg.data])

    def buzz(self, mode: np.uint8, value: np.uint8):
        data = f"BUZ{mode}{value}"
        self.uart.write(data.encode('ascii'))

    def RGB(self, LED_num: np.uint8, mode: np.uint8, value: np.uint16):
        '''
        LED_num: uint8
            0 - Status LED 1
            1 - Status LED 2
        mode: uint8
            0 - Static LED
            1 - Blinking LED
            2 - Strobing LED
        value: uint16
            RGB565
        '''
        self.uart.write(f"RGB{LED_num}{mode}{value}")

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
            else:
                self.get_logger().warn(f'Received Unknown Serial Message From Front Panel: "{line}"')
        self.get_logger().info(f'command: {command}')

def main(args=None):
    rclpy.init(args=args)
    node = FrontPanel()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()

