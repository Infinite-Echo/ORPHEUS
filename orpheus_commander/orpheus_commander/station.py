from rclpy.node import Node
import rclpy
from geometry_msgs.msg import PoseStamped

class Station(PoseStamped):
    def __init__(self, station_name: str = 'station 1', station_id: int = 1, pose: list = []):
        super().__init__()
        self.header.frame_id = 'map'
        self.station_name = station_name
        self.station_id = station_id

    def get_pose(self, node: Node) -> PoseStamped:
        self.header.stamp = node.get_clock().now().to_msg()
        return self

    def set_header_time(self, time):
        self.header.stamp = time
    
    def to_yaml(self):
        pass