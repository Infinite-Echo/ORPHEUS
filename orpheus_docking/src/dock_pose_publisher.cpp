// Copyright (c) 2024 Open Navigation LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "isaac_ros_apriltag_interfaces/msg/april_tag_detection_array.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "tf2_ros/transform_broadcaster.h"
#include "geometry_msgs/msg/transform_stamped.hpp"

using std::placeholders::_1;

class DockPosePublisher : public rclcpp::Node
{
public:
  DockPosePublisher()
  : Node("dock_pose_publisher")
  {
    subscription_ = this->create_subscription<isaac_ros_apriltag_interfaces::msg::AprilTagDetectionArray>(
      "tag_detections", 10, std::bind(&DockPosePublisher::detectionCallback, this, _1));
    publisher_ = this->create_publisher<geometry_msgs::msg::PoseStamped>("detected_dock_pose", 10);

    // If you don't expect multiple detections in a scene, use the only apriltag.
    use_first_detection_ = this->declare_parameter("use_first_detection", true);

    // If you expect multiple detections in a scene, specify which you want to use.
    dock_tag_family_ = this->declare_parameter("dock_tag_family", "tag36h11");
    dock_tag_id_ = this->declare_parameter("dock_tag_id", 585);

    // Create TF broadcaster.
    tf_broadcaster_ = std::make_shared<tf2_ros::TransformBroadcaster>(this);
  }

private:
  void detectionCallback(const isaac_ros_apriltag_interfaces::msg::AprilTagDetectionArray::SharedPtr msg)
  {
    geometry_msgs::msg::PoseStamped p;

    // Loop through detections.
    for (unsigned int i = 0; i != msg->detections.size(); i++) {
      // If not using the first detection, check for the tag family and id.
      if (!use_first_detection_) {
        if (msg->detections[i].family == dock_tag_family_ && msg->detections[i].id == dock_tag_id_) {
          // Update header with current system time and fixed frame "odom".
          p.header = msg->header;
          p.header.stamp = this->get_clock()->now();
          p.header.frame_id = "imx219_link";  // Change to your desired fixed frame if needed.
          p.pose = msg->detections[i].pose.pose.pose;
          publisher_->publish(p);
          publishTransform(p);
          return;
        }
      } else {
        // Use the first detection found.
        p.header = msg->header;
        p.header.stamp = this->get_clock()->now();
        p.header.frame_id = "imx219_link";  // Ensure consistency in your TF tree.
        p.pose = msg->detections[0].pose.pose.pose;
        publisher_->publish(p);
        publishTransform(p);
        return;
      }
    }
  }

  void publishTransform(const geometry_msgs::msg::PoseStamped & pose_stamped)
  {
    geometry_msgs::msg::TransformStamped transformStamped;
    transformStamped.header.stamp = pose_stamped.header.stamp;
    transformStamped.header.frame_id = pose_stamped.header.frame_id;
    // Use a consistent child frame name. This is the frame representing the dock's location.
    transformStamped.child_frame_id = "tag_dock_frame";

    // Fill in translation and rotation from the pose.
    transformStamped.transform.translation.x = pose_stamped.pose.position.x;
    transformStamped.transform.translation.y = pose_stamped.pose.position.y;
    transformStamped.transform.translation.z = pose_stamped.pose.position.z;
    transformStamped.transform.rotation = pose_stamped.pose.orientation;

    tf_broadcaster_->sendTransform(transformStamped);
  }

  std::string dock_tag_family_;
  int dock_tag_id_;
  bool use_first_detection_;
  rclcpp::Subscription<isaac_ros_apriltag_interfaces::msg::AprilTagDetectionArray>::SharedPtr subscription_;
  rclcpp::Publisher<geometry_msgs::msg::PoseStamped>::SharedPtr publisher_;
  std::shared_ptr<tf2_ros::TransformBroadcaster> tf_broadcaster_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<DockPosePublisher>());
  rclcpp::shutdown();
  return 0;
}
