from rclpy.node import Node
import yaml
from geometry_msgs.msg import PoseStamped, Pose
from std_msgs.msg import String

def parse_command(command_msg: String):
    