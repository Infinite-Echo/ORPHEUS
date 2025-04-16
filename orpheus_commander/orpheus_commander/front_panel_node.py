import rclpy
import rclpy.callback_groups
import rclpy.exceptions
import rclpy.executors
from rclpy import Parameter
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
from action_msgs.msg import GoalStatusArray, GoalInfo, GoalStatus
from std_msgs.msg import Empty as EmptyMsg
from std_srvs.srv import Empty as EmptySrv
from builtin_interfaces.msg import Time as TimeMsg
from rclpy.time import Time
from nav2_msgs.action import NavigateThroughPoses, NavigateToPose
from slam_toolbox.srv import DeserializePoseGraph
from geometry_msgs.msg import Pose2D, PoseWithCovarianceStamped, PoseWithCovariance
from transforms3d.euler import quat2euler

WHITE = [100, 100, 100]
RED = [100, 0, 0]
ORANGE = [0, 0, 0]
YELLOW = [0, 0, 0]
GREEN = [0, 100, 0]
BLUE = [0, 0, 100]
CYAN = [0, 0xFF, 0xFD]
PURPLE = [100, 0, 100]

class FrontPanel(Node):
    ROBOT_STATUS_COLORS = {
        'INIT': WHITE, #IDLING
        'SUCCESS': WHITE, #IDLING
        'IDLING': GREEN, #IDLING
        'REBOOTING': YELLOW, #REBOOTING
        'NAVIGATING': BLUE, #NAVIGATING
        'RECOVERING': CYAN, #RECOVERING
        'CHARGING': ORANGE, #CHARGING
        'ERROR': RED, #ERROR
        'MANUAL': PURPLE, #MANUAL
        'DOCKING FAILED': RED, #MANUAL
        'UNDOCKING FAILED': RED, #MANUAL
        'NAV FAILED': RED, #MANUAL
        'RESUMING': BLUE, #MANUAL
        'SUCCESS': GREEN, #MANUAL
        'RECOVER FAILED': RED, #MANUAL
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
        self.uart_tx_buffer = []
        self.last_status_sent = ''
        self.status = 'INIT'
        self.status_time = self.get_clock().now()
        self.front_panel_ready_flag = True
        self.navigator = navigator_node
        self.command_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.status_cb_group = rclpy.callback_groups.ReentrantCallbackGroup()
        self.command_sub = self.create_subscription(String, '/commands', self.parse_command, 10, callback_group=self.command_cb_group)
        self.uart = serial.Serial(port=self.serial_port, baudrate=115200, parity=serial.PARITY_NONE, timeout=0.5)
        self.status_pub = self.create_publisher(String, '/status', 10, callback_group=self.command_cb_group)
        self.status_timer = self.create_timer(1.0, self.status_cb, callback_group=self.status_cb_group)
        self.navigate_to_pose_status_sub = self.create_subscription(GoalStatusArray, '/navigate_to_pose/_action/status', 
                                                               self.navigate_to_pose_status_cb, 10, callback_group=self.status_cb_group)
        self.dock_status_sub = self.create_subscription(GoalStatusArray, '/dock_robot/_action/status', 
                                                               self.dock_robot_status_cb, 10, callback_group=self.status_cb_group)
        self.undock_status_sub = self.create_subscription(GoalStatusArray, '/undock_robot/_action/status', 
                                                               self.undock_robot_status_cb, 10, callback_group=self.status_cb_group)
        self.wait_status_sub = self.create_subscription(GoalStatusArray, '/wait/_action/status', 
                                                               self.recovery_status_cb, 10, callback_group=self.status_cb_group)
        self.backup_status_sub = self.create_subscription(GoalStatusArray, '/backup/_action/status', 
                                                               self.recovery_status_cb, 10, callback_group=self.status_cb_group)
        self.spin_status_sub = self.create_subscription(GoalStatusArray, '/spin/_action/status', 
                                                               self.recovery_status_cb, 10, callback_group=self.status_cb_group)
        self.localize_sub = self.create_subscription(PoseWithCovarianceStamped, '/localization_result', self.localize_cb, 
                                                                10, callback_group=self.command_cb_group)
        self.grid_search_client = self.create_client(EmptySrv, '/trigger_grid_search_localization', callback_group=self.command_cb_group)
        self.localize_client = self.create_client(DeserializePoseGraph, '/slam_toolbox/deserialize_map', callback_group=self.command_cb_group)
        self.ip_sub = self.create_subscription(String, '/ip', self.ip_cb, 10, callback_group=self.command_cb_group)
        self.uart_timer = self.create_timer(0.5, self.read_uart, self.command_cb_group)
        self.battery_monitor = BatteryMonitor(self, self.uart)
        uart_send_rgb(self.uart, 0, 0, 100, 0, 0) # Set Power LED
        # uart_send_rgb(self.uart, 1, 0, 100, 0, 0) # Set Power LED
        self.get_logger().info('Front Panel Node Intialized')

    def ip_cb(self, msg: String):
        uart_send_ip(self.uart, msg.data)

    def localize_cb(self, msg: PoseWithCovarianceStamped):
        localize_req = DeserializePoseGraph.Request()
        localize_req.filename = self.map_file
        localize_req.match_type = DeserializePoseGraph.Request.START_AT_GIVEN_POSE
        localize_req.initial_pose.x = msg.pose.pose.position.x
        localize_req.initial_pose.y = msg.pose.pose.position.y
        rpy = quat2euler([
            msg.pose.pose.orientation.w,
            msg.pose.pose.orientation.x,
            msg.pose.pose.orientation.y,
            msg.pose.pose.orientation.z,
        ], 'sxyz')
        localize_req.initial_pose.theta = rpy[2]
        if self.localize_client.service_is_ready():
            self.get_logger().info(f'Attempting Automatic Localization...')
            self.localize_client.call_async(localize_req)

    def navigate_to_pose_status_cb(self, msg: GoalStatusArray):
        goal_info = msg.status_list.pop()
        goal_time = Time.from_msg(goal_info.goal_info.stamp)
        # self.get_logger().info(f'Status Time: {goal_time}')
        if goal_time >= self.status_time:
            self.status_time = goal_time
            if goal_info.status == GoalStatus.STATUS_EXECUTING:
                self.status = 'NAVIGATING'
            elif goal_info.status == GoalStatus.STATUS_SUCCEEDED:
                self.status = 'SUCCESS'
            elif goal_info.status == GoalStatus.STATUS_ABORTED:
                self.status = 'NAV FAILED'
                #potentially send error

    def dock_robot_status_cb(self, msg: GoalStatusArray):
        goal_info = msg.status_list.pop()
        goal_time = Time.from_msg(goal_info.goal_info.stamp)
        if goal_time >= self.status_time:
            self.status_time = goal_time
            if goal_info.status == GoalStatus.STATUS_EXECUTING:
                self.status = 'DOCKING'
            elif goal_info.status == GoalStatus.STATUS_SUCCEEDED:
                self.status = 'CHARGING'
                #NOTE: confirm charging with batt monitor in deployment
            elif goal_info.status == GoalStatus.STATUS_ABORTED:
                self.status = 'DOCKING FAILED'
                #potentially send error

    def undock_robot_status_cb(self, msg: GoalStatusArray):
        goal_info = msg.status_list.pop()
        goal_time = Time.from_msg(goal_info.goal_info.stamp)
        if goal_time >= self.status_time:
            self.status_time = goal_time
            if goal_info.status == GoalStatus.STATUS_EXECUTING:
                self.status = 'UNDOCKING'
            elif goal_info.status == GoalStatus.STATUS_SUCCEEDED:
                self.status = 'IDLING'
                #NOTE: Possibly need to relocalize after undocking (apriltag or occupancy grid)
            elif goal_info.status == GoalStatus.STATUS_ABORTED:
                self.status = 'UNDOCKING FAILED'
                #potentially send error

    def recovery_status_cb(self, msg: GoalStatusArray):
        goal_info = msg.status_list.pop()
        goal_time = Time.from_msg(goal_info.goal_info.stamp)
        if goal_time >= self.status_time:
            self.status_time = goal_time
            if goal_info.status == GoalStatus.STATUS_EXECUTING:
                self.status = 'RECOVERING'
            elif goal_info.status == GoalStatus.STATUS_SUCCEEDED:
                self.status = 'RESUMING'
                #NOTE: Possibly need to relocalize after undocking (apriltag or occupancy grid)
            elif goal_info.status == GoalStatus.STATUS_ABORTED:
                self.status = 'RECOVER FAILED'
                #potentially send error

    def status_cb(self):
        if self.status != self.last_status_sent:
            self.status_pub.publish(String(data=self.status))
            uart_send_status(self.uart, self.status)
            try:
                color = self.ROBOT_STATUS_COLORS[self.status.upper()]
                self.get_logger().info(f'STATUS: {self.status}')
                uart_send_rgb(self.uart, 1, 1, color[0], color[1], color[2])
                uart_send_rgb(self.uart, 2, 1, color[0], color[1], color[2])
            except KeyError:
                self.get_logger().warn(f'Unknown Status: "{self.status}"')
            self.last_status_sent = self.status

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
            self.localize()
        else:
            self.get_logger().warn(f'Received Unknown Serial Message From Front Panel: "{line}"')

    def localize(self):
        if self.grid_search_client.service_is_ready():
                self.grid_search_client.call_async(EmptySrv.Request())

    def navigate_to_station(self, station_id: int = 0, duration: int = 30):
        if station_id == 0:
            self.home()
        elif int(station_id) in self.stations:
            self.get_logger().info(f'Sending navigation goal to Station {station_id}')
            self.cancel_task()
            self.navigator.goToPose(self.stations[station_id].get_pose(self))
            self.stay(duration)
        else:
            self.get_logger().warn(f'Requested station id "{station_id}" not in database')

    def home(self):
        self.cancel_task()
        dock_pose = self.stations[0].get_pose(self)
        # self.navigator.goToPose(dock_pose)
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
        self.declare_parameter('station_database_file', '')
        self.declare_parameter('map_file', '')
        self.declare_parameter('serial_port', '/dev/ttyTHS1')
        self.station_database_file = self.get_parameter('station_database_file').get_parameter_value().string_value
        self.serial_port = self.get_parameter('serial_port').get_parameter_value().string_value
        self.map_file = self.get_parameter('map_file').get_parameter_value().string_value
        self.init_stations()

    def init_stations(self):
        if self.station_database_file != '':
            try:
                with open(self.station_database_file, 'r') as file:
                    stations_yaml = yaml.load(file, Loader=yaml.FullLoader)
                    stations = stations_yaml['Stations']
                    for station in stations:
                        self.stations[station['id']] = Station(station['name'], station['id'], 
                                                               station['global_pose'], station['global_orientation'])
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