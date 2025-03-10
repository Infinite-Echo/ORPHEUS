import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String
import rclpy.time
from nav2_simple_commander.robot_navigator import BasicNavigator

class OrpheusCommander(BasicNavigator):
    def __init__(self):
        super().__init__('orpheus_commander')
        self.command_sub = self.create_subscription(String, '/commands', self.command_callback, 10)     

    def command_callback(self, msg):
        self.parse_command(msg)

    def load_map(self, map_id: int = 0):
        # load default map
        map_filepath = ''
        self.changeMap(map_filepath)
        pass
        
    def navigate_to_station(self, station_id: int = 0):
        if station_id == 0:
            self.home()

    def home(self):
        
        self.goToPose()

    def parse_command(command_msg: String):
        command = command_msg.data
        

def main(args=None):
    rclpy.init(args=args)
    node = OrpheusCommander()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()

