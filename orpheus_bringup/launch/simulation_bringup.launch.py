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
    pub_odom_tf = LaunchConfiguration('pub_odom_tf')
    nav_to_pose_bt = LaunchConfiguration('nav_to_pose_bt')
    slam_map_file = LaunchConfiguration('slam_map_file')
    slam_mode = LaunchConfiguration('slam_mode')
    use_navigation = LaunchConfiguration('use_navigation')
    use_docking = LaunchConfiguration('use_docking')
    use_isaac_ros_argus = LaunchConfiguration('use_isaac_ros_argus')
    use_isaac_ros_apriltag = LaunchConfiguration('use_isaac_ros_apriltag')
    use_jetson_stats = LaunchConfiguration('use_jetson_stats')
    use_isaac_ros_localization = LaunchConfiguration('use_isaac_ros_localization')
    front_panel_serial_port = LaunchConfiguration('front_panel_serial_port')
    grid_occupancy_image = LaunchConfiguration('grid_occupancy_image')
    map_dir = LaunchConfiguration('map_dir')
    map_name = LaunchConfiguration('map_name')
    stations_dir = LaunchConfiguration('stations_dir')
    station_database_name = LaunchConfiguration('station_database_name')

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
            bringup_dir, 'maps', 'doorway_sim/doorway_sim_apr17.yaml'),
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
        'use_composition', default_value='True',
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
        default_value='False',
        description='Whether to start RVIZ')

    declare_simulator_cmd = DeclareLaunchArgument(
        'headless',
        default_value='False',
        description='Whether to execute gzclient)')

    # this should override all other world configurations
    declare_world_cmd = DeclareLaunchArgument(
        'world',
        default_value='doorway.sdf',
        description='Full path to world model file to load')

    declare_robot_name_cmd = DeclareLaunchArgument(
        'robot_name',
        default_value='orpheus',
        description='name of the robot')
    
    declare_pub_odom_tf_cmd = DeclareLaunchArgument(
        'pub_odom_tf',
        default_value='False',
        description='Whether to publish the transform frame for odometry')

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
    
    declare_nav_to_pose_bt_cmd = DeclareLaunchArgument(
        'nav_to_pose_bt',
        default_value=os.path.join(bringup_dir, 'params', 'navigate_recovery_and_replanning_if_invalid.xml')
    )

    declare_use_navigation_cmd = DeclareLaunchArgument(
        'use_navigation', default_value='True'
    )

    declare_slam_map_file_cmd = DeclareLaunchArgument(
        'slam_map_file',
        default_value=os.path.join(bringup_dir, 'maps', 'doorway_sim', 'doorway_sim_apr17'))
    
    declare_slam_mode_cmd = DeclareLaunchArgument(
        'slam_mode',
        default_value='mapping'
    )

    declare_use_docking_cmd = DeclareLaunchArgument(
        'use_docking', default_value='True',
    )

    declare_use_isaac_ros_argus_cmd = DeclareLaunchArgument(
        'use_isaac_ros_argus', default_value='False',
    )

    declare_use_isaac_ros_apriltag_cmd = DeclareLaunchArgument(
        'use_isaac_ros_apriltag', default_value='True',
    )

    declare_use_jetson_stats_cmd = DeclareLaunchArgument(
        'use_jetson_stats', default_value='False',
    )

    declare_use_isaac_ros_localization_cmd = DeclareLaunchArgument(
        'use_isaac_ros_localization', default_value='True',
    )

    declare_front_panel_serial_port_cmd = DeclareLaunchArgument(
        'front_panel_serial_port', default_value='/dev/pts/3',
    )

    declare_grid_occupancy_image_cmd = DeclareLaunchArgument(
        'grid_occupancy_image', default_value='doorway_sim_apr17.png',
    )

    declare_map_dir_cmd = DeclareLaunchArgument(
        'map_dir', default_value=os.path.join(bringup_dir, 'maps'),
    )

    declare_map_name_cmd = DeclareLaunchArgument(
        'map_name', default_value='empty',
    )

    declare_stations_dir_cmd = DeclareLaunchArgument(
        'stations_dir', default_value=os.path.join(bringup_dir, 'stations'),
    )

    declare_station_database_name_cmd = DeclareLaunchArgument(
        'station_database_name', default_value='location_db.yaml',
    )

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
                          'pub_odom_tf': pub_odom_tf,
                          'nav_to_pose_bt': nav_to_pose_bt,
                          'slam_map_file': slam_map_file,
                          'slam_mode': slam_mode,
                          'use_navigation': use_navigation,
                          'use_docking': use_docking,
                          'use_isaac_ros_argus': use_isaac_ros_argus,
                          'use_isaac_ros_apriltag': use_isaac_ros_apriltag,
                          'use_isaac_ros_localization': use_isaac_ros_localization,
                          'use_jetson_stats': use_jetson_stats,
                          'front_panel_serial_port': front_panel_serial_port,
                          'grid_occupancy_image': grid_occupancy_image,
                          'map_dir': map_dir,
                          'map_name': map_name,
                          'stations_dir': stations_dir,
                          'station_database_name': station_database_name,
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
    ld.add_action(declare_use_docking_cmd)
    ld.add_action(declare_use_jetson_stats_cmd)
    ld.add_action(declare_use_isaac_ros_localization_cmd)
    ld.add_action(declare_front_panel_serial_port_cmd)

    ld.add_action(declare_rviz_config_file_cmd)
    ld.add_action(declare_pub_odom_tf_cmd)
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
    ld.add_action(declare_nav_to_pose_bt_cmd)
    ld.add_action(declare_use_navigation_cmd)
    ld.add_action(declare_slam_map_file_cmd)
    ld.add_action(declare_slam_mode_cmd)
    ld.add_action(declare_use_isaac_ros_argus_cmd)
    ld.add_action(declare_use_isaac_ros_apriltag_cmd)
    ld.add_action(declare_grid_occupancy_image_cmd)
    ld.add_action(declare_map_dir_cmd)
    ld.add_action(declare_map_name_cmd)
    ld.add_action(declare_stations_dir_cmd)
    ld.add_action(declare_station_database_name_cmd)

    # Add any conditioned actions
    ld.add_action(gz_sim)
    ld.add_action(spawn)
    ld.add_action(bridge)

    # Add the actions to launch all of the navigation nodes
    ld.add_action(start_robot_state_publisher_cmd)
    ld.add_action(joint_state_pub)
    # ld.add_action(robot_localization_node)
    ld.add_action(rviz_cmd)
    ld.add_action(bringup_cmd)

    return ld
