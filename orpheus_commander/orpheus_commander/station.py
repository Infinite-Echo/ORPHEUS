from rclpy.node import Node
import rclpy
from geometry_msgs.msg import PoseStamped

class Station():
    def __init__(self, station_name: str = 'station 1', station_id: int = 1, pose: list = [], orientation: list = []):
        super().__init__()
        self.pose_stamped = PoseStamped()
        self.pose_stamped.header.frame_id = 'map'
        self.station_name = station_name
        self.station_id = station_id
        self.pose_stamped.pose.position.x = pose[0]
        self.pose_stamped.pose.position.y = pose[1]
        self.pose_stamped.pose.orientation.x = orientation[0]
        self.pose_stamped.pose.orientation.y = orientation[1]
        self.pose_stamped.pose.orientation.z = orientation[2]
        self.pose_stamped.pose.orientation.w = orientation[3]

    def get_pose(self, node: Node) -> PoseStamped:
        self.pose_stamped.header.stamp = node.get_clock().now().to_msg()
        return self.pose_stamped

    def set_header_time(self, time):
        self.pose_stamped.header.stamp = time
    
    def to_yaml(self):
        pass