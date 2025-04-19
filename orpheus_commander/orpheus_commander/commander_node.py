import rclpy
import rclpy.executors
import rclpy.exceptions
import rclpy.callback_groups
from rclpy import Parameter
from rclpy.node import Node
from rclpy.action import ActionClient
from std_msgs.msg import String, UInt32, UInt8
from geometry_msgs.msg import PoseStamped
from sensor_msgs.msg import BatteryState
from orpheus_commander.battery_monitor import BatteryMonitor
from orpheus_commander.orpheus_navigator import OrpheusNavigator
from orpheus_commander.station import StationManager
from orpheus_commander.status import StatusManager
from orpheus_commander.uart_utils import *
from std_srvs.srv import Empty as EmptySrv
from slam_toolbox.srv import DeserializePoseGraph
from geometry_msgs.msg import Pose2D, PoseWithCovarianceStamped, PoseWithCovariance
from transforms3d.euler import quat2euler
import yaml
import serial
import numpy as np

class FrontPanel(Node):
    def __init__(self, navigator_node: OrpheusNavigator):
        super().__init__('front_panel_node')
        self.stations = {}
        self.init_params()
        self.uart_tx_buffer = []
        self.front_panel_ready_flag = True
        self.last_known_pose = PoseWithCovarianceStamped()
        self.navigator = navigator_node
        self.status_manager = StatusManager(self)
        self.station_manager = StationManager(self)
        self.pose_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.pose_sub = self.create_subscription(PoseWithCovarianceStamped, '/pose', self.pose_cb, 10, callback_group=self.pose_cb_group)
        # self.uart = serial.Serial(port=self.serial_port, baudrate=115200, parity=serial.PARITY_NONE, timeout=0.5)
        # self.battery_monitor = BatteryMonitor(self, self.uart)
        self.command_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.command_sub = self.create_subscription(String, '/commands', self.parse_command, 10, callback_group=self.command_cb_group)
        self.ip_sub = self.create_subscription(String, '/ip', self.ip_cb, 10, callback_group=self.command_cb_group)
        # self.uart_timer = self.create_timer(0.5, self.read_uart, self.command_cb_group)
        # uart_send_rgb(self.uart, 0, 0, 100, 0, 0) # Set Power LED
        self.get_logger().info('Front Panel Node Intialized')

    def ip_cb(self, msg: String):
        uart_send_ip(self.uart, msg.data)

    def pose_cb(self, msg: PoseWithCovarianceStamped):
        self.last_known_pose = msg

    def buzz(self, mode: np.uint8, value: np.uint8):
        # uart_send_buzz(self.uart, mode, value)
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
        # uart_send_rgb(self.uart, LED_num, mode, red, green, blue)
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

    def parse_command(self, msg: String):
        line = msg.data
        command = ''
        self.get_logger().info(f'Got Command: {line}')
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
        elif line.startswith('READY'):
            self.front_panel_ready_flag = True
        elif line.startswith('CLEAR'):
            self.error_flag = False
        elif line.startswith('LOCALIZE'):
            self.station_manager.localize()
        elif line.startswith('STATUS'):
            self.status_manager.set_status(line.removeprefix('STATUS'))
        elif line.startswith('STATION'):
            self.station_manager.create_station_at_pose(self.last_known_pose,
                                                        station_id=int(line.removeprefix('STATION')))
        elif line.startswith('LOAD'):
            self.station_manager.load_map()
            self.get_logger().info('Loaded map test')
        else:
            self.get_logger().warn(f'Received Unknown Serial Message From Front Panel: "{line}"')

    def navigate_to_station(self, station_id: int = 0, duration: int = 30):
        if station_id == 0:
            self.home()
        elif int(station_id) in self.stations:
            # if self.battery_monitor.is_docked:
            #     self.navigator.undockRobot('simple_dock')
            # else:
            #NOTE: NEEDS TO BE CHANGED SO UNDOCKING HAPPENS FIRST AND THEN NAV SO STATION DOESNT HAVE TO BE REQ'D TWICE
            self.get_logger().info(f'Sending navigation goal to Station {station_id}')
            self.cancel_task()
            self.navigator.goToPose(self.station_manager.get_station_pose_from_id(station_id))
            #NOTE: SHOULD CANCEL STAY IF THERE IS AN ERROR
            self.stay(duration)
        else:
            self.get_logger().warn(f'Requested station id "{station_id}" not in database')

    def home(self):
        self.cancel_task()
        dock_pose = self.station_manager.get_station_pose_from_id(0)
        self.navigator.dockRobot(dock_pose, dock_type="simple_dock")

    def stay(self, duration: int = 30):
        #probably should make it so that stay timer doesn't start until navigation is finished
        # May need to handle what happens if another timer is already active
        self.stay_timer = self.create_timer(float(duration*60), self.timer_finished)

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
        self.declare_parameter('serial_port', 'None')
        self.serial_port = self.get_parameter('serial_port').get_parameter_value().string_value
        if self.serial_port == 'None':
            self.serial_port = None
            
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