import rclpy
import rclpy.callback_groups
import rclpy.exceptions
import rclpy.executors
from rclpy import Parameter
from rclpy.action import ActionClient
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String, UInt32, UInt8
from serial import Serial
import numpy as np
from orpheus_commander.uart_utils import *
from action_msgs.msg import GoalStatusArray, GoalInfo, GoalStatus
from std_msgs.msg import Empty as EmptyMsg
from std_srvs.srv import Empty as EmptySrv
from builtin_interfaces.msg import Time as TimeMsg
from rclpy.time import Time
from nav2_msgs.action import NavigateThroughPoses, NavigateToPose
from slam_toolbox.srv import DeserializePoseGraph
from flask_socketio import SocketIO, emit

WHITE = [50,50,50]
RED = [50,0,0]
ORANGE = [50,25,0]
YELLOW = [25,25,0]
GREEN = [0,50,0]
BLUE = [0,0,50]
CYAN = [0,0xFF,0xFD]
PURPLE = [50,0,50]
OFF = [0, 0, 0]

STATIC = 0
FLASHING = 1

ROBOT_STATUS_LED1_LUT = {
    'INIT'            : (FLASHING, WHITE),
    'INITIALIZING'    : (FLASHING, WHITE),
    'IDLE'            : (STATIC, WHITE),
    'IDLING'          : (STATIC, WHITE),
    'CHARGING'        : (FLASHING, ORANGE),
    'FULLY CHARGED'   : (STATIC, ORANGE),
    'REBOOTING'       : (FLASHING, WHITE),
    'RECOVERING'      : (FLASHING, YELLOW),
    'RESUMING'        : (FLASHING, GREEN),
    'NAVIGATING'      : (FLASHING, GREEN),
    'SUCCESS'         : (STATIC, GREEN),
    'ERROR'           : (FLASHING, RED),
    'NAV FAILED'      : (STATIC, RED),
    'DOCKING FAILED'  : (FLASHING, RED),
    'UNDOCKING FAILED': (FLASHING, RED),
    'STOPPING'        : (FLASHING, RED),
    'USER STOPPED'    : (STATIC, WHITE),
    'MANUAL'          : (FLASHING, PURPLE),
}

ROBOT_STATUS_LED2_LUT = {
    'RECOVERING'      : (FLASHING, GREEN),
    'RESUMING'        : (STATIC, GREEN),
    'SUCCESS'         : (STATIC, OFF),
    'RECOVER FAILED'  : (STATIC, RED),
    'NAV FAILED'      : (STATIC, RED),
}

class StatusManager():
    def __init__(self, node: Node, socketio: SocketIO, uart: Serial = None):
        self.node = node
        self.uart = uart
        self.socketio = socketio
        self.last_status_sent = ''
        self.status = 'INITIALIZING'
        self.init_params()
        self.status_time = self.node.get_clock().now()
        self.status_cb_group = rclpy.callback_groups.ReentrantCallbackGroup()
        self.status_timer_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.status_pub = self.node.create_publisher(String, '/status', 10, callback_group=self.status_cb_group)
        self.status_timer = self.node.create_timer(1.0, self.status_cb, callback_group=self.status_timer_cb_group)
        self.follow_path_status_sub = self.node.create_subscription(GoalStatusArray, '/follow_path/_action/status', 
                                                               self.follow_path_status_cb, 10, callback_group=self.status_cb_group)
        self.dock_status_sub = self.node.create_subscription(GoalStatusArray, '/dock_robot/_action/status', 
                                                               self.dock_robot_status_cb, 10, callback_group=self.status_cb_group)
        self.undock_status_sub = self.node.create_subscription(GoalStatusArray, '/undock_robot/_action/status', 
                                                               self.undock_robot_status_cb, 10, callback_group=self.status_cb_group)
        self.wait_status_sub = self.node.create_subscription(GoalStatusArray, '/wait/_action/status', 
                                                               self.recovery_status_cb, 10, callback_group=self.status_cb_group)
        self.backup_status_sub = self.node.create_subscription(GoalStatusArray, '/backup/_action/status', 
                                                               self.recovery_status_cb, 10, callback_group=self.status_cb_group)
        self.spin_status_sub = self.node.create_subscription(GoalStatusArray, '/spin/_action/status', 
                                                               self.recovery_status_cb, 10, callback_group=self.status_cb_group)

    def init_params(self):
        pass

    def get_status(self) -> str:
        return self.status

    def set_status(self, status: str, update_now = False):
        self.status = status
        if update_now:
            self.status_cb()

    def emit_status(self):
        self.socketio.emit('status', {'status': self.get_status()})

    def status_cb(self):
        status = self.get_status()
        if status != self.last_status_sent:
            self.last_status_sent = status
            self.status_pub.publish(String(data=status))
            if self.uart != None:
                uart_send_status(self.uart, status)
            self.socketio.emit('status', {'status': status})
            if status in ROBOT_STATUS_LED1_LUT:
                mode, color = ROBOT_STATUS_LED1_LUT[status]
                self.node.RGB(1, mode, color[0], color[1], color[2])
            if status in ROBOT_STATUS_LED2_LUT:
                mode, color = ROBOT_STATUS_LED2_LUT[status]
                self.node.RGB(2, mode, color[0], color[1], color[2])

    def follow_path_status_cb(self, msg: GoalStatusArray):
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
            elif goal_info.status == GoalStatus.STATUS_CANCELED:
                self.status = 'USER STOPPED'
            elif goal_info.status == GoalStatus.STATUS_CANCELING:
                self.status = 'STOPPING'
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
            elif goal_info.status == GoalStatus.STATUS_CANCELED:
                self.status = 'USER STOPPED'
            elif goal_info.status == GoalStatus.STATUS_CANCELING:
                self.status = 'STOPPING'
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
            elif goal_info.status == GoalStatus.STATUS_CANCELED:
                self.status = 'USER STOPPED'
            elif goal_info.status == GoalStatus.STATUS_CANCELING:
                self.status = 'STOPPING'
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
            elif goal_info.status == GoalStatus.STATUS_CANCELED:
                self.status = 'USER STOPPED'
            elif goal_info.status == GoalStatus.STATUS_CANCELING:
                self.status = 'STOPPING'
                #potentially send error