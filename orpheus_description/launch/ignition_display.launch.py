# Copyright 2022 Open Source Robotics Foundation, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, Command

from launch_ros.actions import Node


def generate_launch_description():
    # Configure ROS nodes for launch

    # Setup project paths
    pkg_share = get_package_share_directory("orpheus_description")
    default_model_path = os.path.join(pkg_share, "src/urdf/orpheus.xacro")
    pkg_ros_gz_sim = get_package_share_directory("ros_gz_sim")
    orpheus_gz_pkg_share = get_package_share_directory("orpheus_gazebo")
    default_world_path = os.path.join(orpheus_gz_pkg_share, "worlds/depot_world.sdf")

    # Setup to launch the simulator and Gazebo world
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, "launch", "gz_sim.launch.py")
        ),
        launch_arguments={"gz_args": f"-r {default_world_path}"}.items(),
    )

    # Takes the description and joint angles as inputs and publishes the 3D poses of the robot links
    robot_desc = Command(["xacro ", LaunchConfiguration("model")])
    params = {"use_sim_time": True, "robot_description": robot_desc}
    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        parameters=[params],
        arguments=[],
    )

    joint_state_publisher = Node(
        package="joint_state_publisher",
        executable="joint_state_publisher",
        name="joint_state_publisher",
        parameters=[params],
    )

    # Visualize in RViz
    rviz = Node(
        package="rviz2",
        executable="rviz2",
        arguments=[
            "-d",
            os.path.join(pkg_share, "rviz", "orpheus.rviz"),
        ],
        condition=IfCondition(LaunchConfiguration("rviz")),
    )

    spawn = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-name",
            "orpheus",
            "-x",
            "0.0",
            "-z",
            "1.0",
            "-Y",
            "0.0",
            "-topic",
            "/robot_description",
        ],
        output="screen",
    )

    bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        arguments=[
            # Clock (IGN -> ROS2)
            "/clock@rosgraph_msgs/msg/Clock@gz.msgs.Clock",
            # Joint states (IGN -> ROS2)
            "/joint_states@sensor_msgs/msg/JointState@gz.msgs.Model",
            # CMD VEL (ROS2 -> IGN)
            "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
            # ODOM (IGN -> ROS2)
            "/odom@nav_msgs/msg/Odometry@gz.msgs.Odometry",
            # LIDAR (IGN -> ROS2)
            "/scan@sensor_msgs/msg/LaserScan@gz.msgs.LaserScan",
            # # LIDAR POINTCLOUD (IGN -> ROS2)
            "/scan/points@sensor_msgs/msg/PointCloud2@gz.msgs.PointCloudPacked",
            # TF (IGN -> ROS2)
            "/tf@tf2_msgs/msg/TFMessage@gz.msgs.Pose_V"
        ],
        remappings=[
            ("/world/depot_world/model/orpheus/joint_state", "joint_states"),
            ("/model/orpheus/cmd_vel", "cmd_vel"),
            ("/model/orpheus/odometry", "odom"),
            ("/model/orpheus/tf", "tf"),
        ],
        output="screen",
    )

    lidar_tf_repub = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        arguments=[
            '--x', '0',
            '--y', '0',
            '--z', '0',
            '--yaw', '0',
            '--pitch', '0',
            '--roll', '0',
            '--frame-id', 'lidar_dummy_link',
            '--child-frame-id', 'orpheus/base_link/gpu_lidar'
        ],
    )

    base_footprint_pub = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        arguments=[
            '--x', '0',
            '--y', '0',
            '--z', '0',
            '--yaw', '0',
            '--pitch', '0',
            '--roll', '0',
            '--frame-id', 'base_link',
            '--child-frame-id', 'base_footprint'
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "model",
                default_value=default_model_path,
                description="Absolute path to robot urdf file",
            ),
            DeclareLaunchArgument(
                "world",
                default_value=default_world_path,
                description="Absolute path to world file",
            ),
            DeclareLaunchArgument(
                "rviz", default_value="true", description="Open RViz."
            ),
            gz_sim,
            spawn,
            bridge,
            robot_state_publisher,
            lidar_tf_repub,
            base_footprint_pub,
            rviz,
            # joint_state_publisher,
        ]
    )
