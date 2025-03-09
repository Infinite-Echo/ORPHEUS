import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression, Command, PathJoinSubstitution
from launch_ros.actions import Node


def generate_launch_description():
    # Get the launch directory
    bringup_dir = get_package_share_directory('orpheus_bringup')
    robot_description_dir = get_package_share_directory('orpheus_description')
    pkg_ros_gz_sim = get_package_share_directory("ros_gz_sim")
    launch_dir = os.path.join(bringup_dir, 'launch')

    # Create the launch configuration variables
    slam = LaunchConfiguration('slam')
    map_yaml_file = LaunchConfiguration('map')
    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')
    autostart = LaunchConfiguration('autostart')
    use_composition = LaunchConfiguration('use_composition')
    use_respawn = LaunchConfiguration('use_respawn')
    use_lidar = LaunchConfiguration('use_lidar')
    use_vesc = LaunchConfiguration('use_vesc')

    # Launch configuration variables specific to simulation
    rviz_config_file = LaunchConfiguration('rviz_config_file')
    use_simulator = LaunchConfiguration('use_simulator')
    use_robot_state_pub = LaunchConfiguration('use_robot_state_pub')
    use_rviz = LaunchConfiguration('use_rviz')
    headless = LaunchConfiguration('headless')
    world = LaunchConfiguration('world')
    pose = {'x': LaunchConfiguration('x_pose', default='-2.00'),
            'y': LaunchConfiguration('y_pose', default='-0.50'),
            'z': LaunchConfiguration('z_pose', default='0.01'),
            'R': LaunchConfiguration('roll', default='0.00'),
            'P': LaunchConfiguration('pitch', default='0.00'),
            'Y': LaunchConfiguration('yaw', default='0.00')}
    robot_name = LaunchConfiguration('robot_name')
    robot_urdf = LaunchConfiguration('robot_urdf')

    remappings = [('/tf', 'tf'),
                  ('/tf_static', 'tf_static')]

    # Declare the launch arguments

    declare_slam_cmd = DeclareLaunchArgument(
        'slam',
        default_value='True',
        description='Whether run a SLAM')

    # this should override all other map configurations
    declare_map_yaml_cmd = DeclareLaunchArgument(
        'map',
        default_value=os.path.join(
            bringup_dir, 'maps', 'example_map.yaml'),
        description='Full path to map file to load')

    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='True',
        description='Use simulation (Gazebo) clock if true')

    declare_params_file_cmd = DeclareLaunchArgument(
        'params_file',
        default_value=os.path.join(bringup_dir, 'params', 'orpheus_nav2_params.yaml'),
        description='Full path to the ROS2 parameters file to use for all launched nodes')

    declare_autostart_cmd = DeclareLaunchArgument(
        'autostart', default_value='True',
        description='Automatically startup the nav2 stack')

    declare_use_composition_cmd = DeclareLaunchArgument(
        'use_composition', default_value='False',
        description='Whether to use composed bringup')

    declare_use_respawn_cmd = DeclareLaunchArgument(
        'use_respawn', default_value='False',
        description='Whether to respawn if a node crashes. Applied when composition is disabled.')

    declare_rviz_config_file_cmd = DeclareLaunchArgument(
        'rviz_config_file',
        default_value=os.path.join(
            bringup_dir, 'rviz', 'orpheus.rviz'),
        description='Full path to the RVIZ config file to use')

    declare_use_simulator_cmd = DeclareLaunchArgument(
        'use_simulator',
        default_value='True',
        description='Whether to start the simulator')

    declare_use_robot_state_pub_cmd = DeclareLaunchArgument(
        'use_robot_state_pub',
        default_value='True',
        description='Whether to start the robot state publisher')

    declare_use_rviz_cmd = DeclareLaunchArgument(
        'use_rviz',
        default_value='True',
        description='Whether to start RVIZ')

    declare_simulator_cmd = DeclareLaunchArgument(
        'headless',
        default_value='False',
        description='Whether to execute gzclient)')

    # this should override all other world configurations
    declare_world_cmd = DeclareLaunchArgument(
        'world',
        default_value='base_world.sdf',
        description='Full path to world model file to load')

    declare_robot_name_cmd = DeclareLaunchArgument(
        'robot_name',
        default_value='orpheus',
        description='name of the robot')

    declare_robot_urdf_cmd = DeclareLaunchArgument(
        'robot_urdf',
        default_value=os.path.join(robot_description_dir, 'src/urdf', 'orpheus.xacro'),
        description='Full path to robot sdf file to spawn the robot in gazebo')
    
    declare_use_lidar_cmd = DeclareLaunchArgument(
        'use_lidar', default_value='False',
        description='Whether to launch the rplidar node')

    declare_use_vesc_cmd = DeclareLaunchArgument(
        'use_vesc', default_value='False',
        description='Whether to launch the vesc nodes')

    #possibly replace with ExecuteProcess later
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, "launch", "gz_sim.launch.py")
        ),
        launch_arguments={"gz_args": [PathJoinSubstitution([bringup_dir, 'worlds', world])]}.items(),
    )

    robot_description = Command(["xacro ", robot_urdf])

    start_robot_state_publisher_cmd = Node(
        condition=IfCondition(use_robot_state_pub),
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time,
                     'robot_description': robot_description}],
        remappings=remappings)
    
    spawn = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-name",
            "orpheus",
            "-x",
            "0.0",
            "-y",
            "0.0",
            "-z",
            "0.15",
            "-topic",
            "/robot_description",
        ],
        output="screen",
    )

    # bridge = Node(
    #     package="ros_gz_bridge",
    #     executable="parameter_bridge",
    #     arguments=[
    #         # Clock (IGN -> ROS2)
    #         "/clock@rosgraph_msgs/msg/Clock@gz.msgs.Clock",
    #         # Joint states (IGN -> ROS2)
    #         "/joint_states@sensor_msgs/msg/JointState@gz.msgs.Model",
    #         # CMD VEL (ROS2 -> IGN)
    #         "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
    #         # ODOM (IGN -> ROS2)
    #         "/odom@nav_msgs/msg/Odometry@gz.msgs.Odometry",
    #         # LIDAR (IGN -> ROS2)
    #         "/scan@sensor_msgs/msg/LaserScan@gz.msgs.LaserScan",
    #         # # LIDAR POINTCLOUD (IGN -> ROS2)
    #         "/scan/points@sensor_msgs/msg/PointCloud2@gz.msgs.PointCloudPacked",
    #         # TF (IGN -> ROS2)
    #         "/tf@tf2_msgs/msg/TFMessage@gz.msgs.Pose_V",
    #         # IMU LEFT (IGN -> ROS2)
    #         "/imu_left@sensor_msgs/msg/Imu@gz.msgs.IMU",
    #         # IMU RIGHT (IGN -> ROS2)
    #         "/imu_right@sensor_msgs/msg/Imu@gz.msgs.IMU"
    #     ],
    #     remappings=[
    #         ("/world/depot_world/model/orpheus/joint_state", "joint_states"),
    #         ("/model/orpheus/cmd_vel", "cmd_vel"),
    #         ("/model/orpheus/odometry", "odom"),
    #         ("/model/orpheus/tf", "tf"),
    #     ],
    #     output="screen",
    # )

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        parameters=[{
            'config_file': os.path.join(bringup_dir, 'params', 'gz_bridge_params.yaml'),
            'qos_overrides./tf_static.publisher.durability': 'transient_local',
        }],
        output='screen'
    )

    joint_state_pub = Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        name='joint_state_publisher',
        parameters=[{'use_sim_time': use_sim_time,
                     'robot_description': robot_description}],
        output=['screen']
    )

    robot_localization_node = Node(
         package='robot_localization',
         executable='ekf_node',
         name='ekf_filter_node',
         output='screen',
         parameters=[os.path.join(bringup_dir, 'params/map_ekf.yaml')]
    )

    # apriltag_node = Node(
    #         package='apriltag_ros',
    #         executable='apriltag_node',
    #         name='apriltag_detector',
    #         parameters=[{
    #             'image_transport': 'raw',
    #             'family': 'tag36h11',
    #             'size': 0.162,  # AprilTag size in meters
    #             'camera_frame': 'camera_mount_base_link'
    #         }],
    #         remappings=[
    #             ('/image_rect', '/camera/image_raw'),
    #             ('/camera_info', '/camera/camera_info')
    #         ],
    #         output='screen'
    #     )

    apriltag_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(launch_dir, 'apriltag_launch.py')),
        launch_arguments={'params_file': params_file,
                          'use_sim_time': use_sim_time}.items(),)
    
    tag_to_pose_node_cmd = Node(
        package='orpheus_localization',
        executable='tag_pose_publisher_node',
        parameters=[{'use_sim_time': use_sim_time}],
    )

    rviz_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(launch_dir, 'rviz_launch.py')),
        condition=IfCondition(use_rviz),
        launch_arguments={'rviz_config': rviz_config_file,
                          'use_sim_time': use_sim_time}.items())

    bringup_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(launch_dir, 'bringup_launch.py')),
        launch_arguments={'slam': slam,
                          'map': map_yaml_file,
                          'use_sim_time': use_sim_time,
                          'params_file': params_file,
                          'autostart': autostart,
                          'use_composition': use_composition,
                          'use_lidar': use_lidar,
                          'use_vesc': use_vesc,
                          'use_respawn': use_respawn}.items())

    # Create the launch description and populate
    ld = LaunchDescription()

    # Declare the launch options
    ld.add_action(declare_slam_cmd)
    ld.add_action(declare_map_yaml_cmd)
    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_params_file_cmd)
    ld.add_action(declare_autostart_cmd)
    ld.add_action(declare_use_composition_cmd)

    ld.add_action(declare_rviz_config_file_cmd)
    ld.add_action(declare_use_simulator_cmd)
    ld.add_action(declare_use_robot_state_pub_cmd)
    ld.add_action(declare_use_rviz_cmd)
    ld.add_action(declare_simulator_cmd)
    ld.add_action(declare_world_cmd)
    ld.add_action(declare_robot_name_cmd)
    ld.add_action(declare_robot_urdf_cmd)
    ld.add_action(declare_use_respawn_cmd)
    ld.add_action(declare_use_lidar_cmd)
    ld.add_action(declare_use_vesc_cmd)

    # Add any conditioned actions
    ld.add_action(gz_sim)
    ld.add_action(spawn)
    ld.add_action(bridge)

    # Add the actions to launch all of the navigation nodes
    ld.add_action(start_robot_state_publisher_cmd)
    ld.add_action(joint_state_pub)
    # ld.add_action(apriltag_cmd)
    # ld.add_action(tag_to_pose_node_cmd)
    # ld.add_action(robot_localization_node)
    ld.add_action(rviz_cmd)
    ld.add_action(bringup_cmd)

    return ld
