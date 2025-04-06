import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped
import rclpy.time
from tf2_ros import Buffer, TransformListener, StaticTransformBroadcaster
from tf2_ros.transform_listener import TransformListener
from apriltag_msgs.msg import AprilTagDetectionArray

class AprilTagToInitialPose(Node):
    def __init__(self):
        super().__init__('apriltag_to_initialpose')
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.pose_pub = self.create_publisher(PoseStamped, '/detected_dock_pose', 10)
        self.create_subscription(AprilTagDetectionArray, '/detections', self.tag_callback, 10)
        
    def tag_callback(self, msg: AprilTagDetectionArray):
        if not msg.detections:
            return  # No tags detected
        pose_msg = PoseStamped()
        for detection in msg.detections:
            tag_frame = detection.id  # Assuming the ID matches the frame name
            if self.tf_buffer.can_transform('base_link', f'tag_{tag_frame}', rclpy.time.Time()):
                # transform = self.tf_buffer.lookup_transform('base_link', f'tag_{tag_frame}', rclpy.time.Time())
                transform = self.tf_buffer.lookup_transform(f'tag_{tag_frame}', 'base_link',  rclpy.time.Time())
                pose_msg.header = msg.header
                pose_msg.pose.position.x = transform.transform.translation.x
                pose_msg.pose.position.y = transform.transform.translation.y
                pose_msg.pose.position.z = transform.transform.translation.z
                pose_msg.pose.orientation = transform.transform.rotation
                self.pose_pub.publish(pose_msg)
                self.get_logger().debug(f'Published initial pose from tag {tag_frame}')
            else:
                self.get_logger().warn(f'Could not find transform for tag {tag_frame}')
                break

def main(args=None):
    rclpy.init(args=args)
    node = AprilTagToInitialPose()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()

