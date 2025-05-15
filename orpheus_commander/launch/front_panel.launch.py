import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, GroupAction,
                            IncludeLaunchDescription, SetEnvironmentVariable)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.actions import PushRosNamespace
from launch_ros.descriptions import ParameterFile
from nav2_common.launch import RewrittenYaml, ReplaceString


def generate_launch_description():
    # Get the launch directory
    bringup_dir = get_package_share_directory('orpheus_bringup')
    launch_dir = os.path.join(bringup_dir, 'launch')
    jetson_stats_dir = get_package_share_directory('isaac_ros_jetson_stats')
    lidar_dir = get_package_share_directory('sllidar_ros2')
    vesc_dir = get_package_share_directory('ros2_vesc')
    urdf_dir = get_package_share_directory('orpheus_description')

    # Create the launch configuration variables
    namespace = LaunchConfiguration('namespace')
    use_namespace = LaunchConfiguration('use_namespace')
    slam = LaunchConfiguration('slam')
    map_yaml_file = LaunchConfiguration('map')
    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')
    autostart = LaunchConfiguration('autostart')
    use_composition = LaunchConfiguration('use_composition')
    use_respawn = LaunchConfiguration('use_respawn')
    log_level = LaunchConfiguration('log_level')
    use_lidar = LaunchConfiguration('use_lidar')
    use_vesc = LaunchConfiguration('use_vesc')
    left_vesc_id = LaunchConfiguration('left_vesc_id')
    right_vesc_id = LaunchConfiguration('right_vesc_id')
    wheel_base = LaunchConfiguration('wheel_base')
    wheel_radius = LaunchConfiguration('wheel_radius')
    gear_ratio = LaunchConfiguration('gear_ratio')
    pub_odom_tf = LaunchConfiguration('pub_odom_tf')
    urdf = LaunchConfiguration('urdf')
    nav_to_pose_bt = LaunchConfiguration('nav_to_pose_bt')
    slam_map_file = LaunchConfiguration('slam_map_file')
    slam_mode = LaunchConfiguration('slam_mode')
    use_navigation = LaunchConfiguration('use_navigation')
    use_isaac_ros_argus = LaunchConfiguration('use_isaac_ros_argus')
    use_isaac_ros_apriltag = LaunchConfiguration('use_isaac_ros_apriltag')
    use_isaac_ros_localization = LaunchConfiguration('use_isaac_ros_localization')
    use_docking = LaunchConfiguration('use_docking')
    use_jetson_stats = LaunchConfiguration('use_jetson_stats')
    # use_web_server = LaunchConfiguration('use_web_server')
    front_panel_serial_port = LaunchConfiguration('front_panel_serial_port')
    grid_occupancy_image = LaunchConfiguration('grid_occupancy_image')
    map_dir = LaunchConfiguration('map_dir')
    map_name = LaunchConfiguration('map_name')
    stations_dir = LaunchConfiguration('stations_dir')
    station_database_name = LaunchConfiguration('station_database_name')

    # Map fully qualified names to relative ones so the node's namespace can be prepended.
    # In case of the transforms (tf), currently, there doesn't seem to be a better alternative
    # https://github.com/ros/geometry2/issues/32
    # https://github.com/ros/robot_state_publisher/pull/30
    # TODO(orduno) Substitute with `PushNodeRemapping`
    #              https://github.com/ros2/launch_ros/issues/56
    remappings = [('/tf', 'tf'),
                  ('/tf_static', 'tf_static')]

    # Create our own temporary YAML files that include substitutions
    param_substitutions = {
        'use_sim_time': use_sim_time,
        'yaml_filename': map_yaml_file,
        'default_nav_to_pose_bt_xml': nav_to_pose_bt}

    # Only it applys when `use_namespace` is True.
    # '<robot_namespace>' keyword shall be replaced by 'namespace' launch argument
    # in config file 'nav2_multirobot_params.yaml' as a default & example.
    # User defined config file should contain '<robot_namespace>' keyword for the replacements.
    params_file = ReplaceString(
        source_file=params_file,
        replacements={'<robot_namespace>': ('/', namespace)},
        condition=IfCondition(use_namespace))

    configured_params = ParameterFile(
        RewrittenYaml(
            source_file=params_file,
            root_key=None,
            param_rewrites=param_substitutions,
            convert_types=True),
        allow_substs=True)

    stdout_linebuf_envvar = SetEnvironmentVariable(
        'RCUTILS_LOGGING_BUFFERED_STREAM', '1')

    declare_slam_map_file_cmd = DeclareLaunchArgument(
        'slam_map_file',
        default_value=os.path.join(bringup_dir, 'maps', 'pki_atrium', 'pki_atrium'))
    
    declare_slam_mode_cmd = DeclareLaunchArgument(
        'slam_mode',
        default_value='mapping'
    )

    declare_left_vesc_id_cmd = DeclareLaunchArgument(
        'left_vesc_id',
        default_value='0x03',
        description='Left VESC CAN ID')

    declare_right_vesc_id_cmd = DeclareLaunchArgument(
        'right_vesc_id',
        default_value='0x02',
        description='Right VESC CAN ID')
    
    declare_wheel_base_cmd = DeclareLaunchArgument(
        'wheel_base',
        default_value='0.44331',
        description='Distance in meters between the left and right wheels')

    declare_wheel_radius_cmd = DeclareLaunchArgument(
        'wheel_radius',
        default_value='0.1016',
        description='Radius in meters of the drive wheels')

    declare_gear_ratio_cmd = DeclareLaunchArgument(
        'gear_ratio',
        default_value='22.67',
        description='Gear ratio (float)')

    declare_urdf_cmd = DeclareLaunchArgument(
        'urdf',
        default_value=os.path.join(urdf_dir, 'src', 'urdf', 'orpheus.xacro')
    )

    declare_nav_to_pose_bt_cmd = DeclareLaunchArgument(
        'nav_to_pose_bt',
        # default_value=os.path.join(bringup_dir, 'params', 'nav_to_pose_recover_replan.xml')
        default_value=os.path.join(bringup_dir, 'params', 'navigate_recovery_and_replanning_if_invalid.xml')
    )

    declare_namespace_cmd = DeclareLaunchArgument(
        'namespace',
        default_value='orpheus',
        description='Top-level namespace')

    declare_use_namespace_cmd = DeclareLaunchArgument(
        'use_namespace',
        default_value='False',
        description='Whether to apply a namespace to the navigation stack')

    declare_slam_cmd = DeclareLaunchArgument(
        'slam',
        default_value='True',
        description='Whether run a SLAM')

    declare_map_yaml_cmd = DeclareLaunchArgument(
        'map',
        default_value=os.path.join(bringup_dir, 'maps', 'pki_atrium', 'pki_atrium.yaml'),
        description='Full path to map yaml file to load')
    
    declare_pub_odom_tf_cmd = DeclareLaunchArgument(
        'pub_odom_tf',
        default_value='False',
        description='Whether to publish the transform frame for odometry')

    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='False',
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
        'use_respawn', default_value='True',
        description='Whether to respawn if a node crashes. Applied when composition is disabled.')

    declare_log_level_cmd = DeclareLaunchArgument(
        'log_level', default_value='info',
        description='log level')

    declare_use_lidar_cmd = DeclareLaunchArgument(
        'use_lidar', default_value='True',
        description='Whether to launch the rplidar node')

    declare_use_vesc_cmd = DeclareLaunchArgument(
        'use_vesc', default_value='True',
        description='Whether to launch the vesc nodes')
    
    declare_use_navigation_cmd = DeclareLaunchArgument(
        'use_navigation', default_value='True'
    )

    declare_use_isaac_ros_argus_cmd = DeclareLaunchArgument(
        'use_isaac_ros_argus', default_value='True',
    )

    declare_use_isaac_ros_apriltag_cmd = DeclareLaunchArgument(
        'use_isaac_ros_apriltag', default_value='True',
    )

    declare_use_isaac_ros_localization_cmd = DeclareLaunchArgument(
        'use_isaac_ros_localization', default_value='True',
    )

    declare_use_docking_cmd = DeclareLaunchArgument(
        'use_docking', default_value='True',
    )

    declare_use_jetson_stats_cmd = DeclareLaunchArgument(
        'use_jetson_stats', default_value='False',
    )

    declare_controller_params_file_cmd = DeclareLaunchArgument(
        'controller_params_file', default_value=os.path.join(bringup_dir, 'params', 'nav2_controller_config.yaml'),
    )

    declare_use_controller_params_file_cmd = DeclareLaunchArgument(
        'use_controller_params_file', default_value='False',
    )

    declare_use_web_server_cmd = DeclareLaunchArgument(
        'use_web_server', default_value='True',
    )

    declare_front_panel_serial_port_cmd = DeclareLaunchArgument(
        'front_panel_serial_port', default_value='/dev/ttyTHS1',
    )

    declare_grid_occupancy_image_cmd = DeclareLaunchArgument(
        'grid_occupancy_image', default_value='pki_atrium.png',
    )

    declare_map_dir_cmd = DeclareLaunchArgument(
        'map_dir', default_value=os.path.join(bringup_dir, 'maps'),
    )

    declare_map_name_cmd = DeclareLaunchArgument(
        'map_name', default_value='pki_atrium',
    )

    declare_stations_dir_cmd = DeclareLaunchArgument(
        'stations_dir', default_value=os.path.join(bringup_dir, 'stations'),
    )

    declare_station_database_name_cmd = DeclareLaunchArgument(
        'station_database_name', default_value='location_db',
    )

    front_panel_node = Node(
        package='orpheus_commander',
        executable='front_panel_node',
        output='screen',
        prefix=['taskset -c 0-1'],
        parameters=[{'serial_port': front_panel_serial_port,
                     'map_dir': map_dir,
                     'map_name': map_name,
                     'stations_dir': stations_dir,
                     'station_database_name': station_database_name,}],
        condition=UnlessCondition(use_sim_time),
    )

    commander_node = Node(
        package='orpheus_commander',
        executable='commander_node',
        output=['screen'],
        parameters=[{'serial_port': front_panel_serial_port,
                     'use_sim_time': use_sim_time,
                     'map_dir': map_dir,
                     'map_name': map_name,
                     'stations_dir': stations_dir,
                     'station_database_name': station_database_name,}],
        condition=IfCondition(use_sim_time),
    )

    # Create the launch description and populate
    ld = LaunchDescription()

    # Set environment variables
    ld.add_action(stdout_linebuf_envvar)

    # Declare the launch options
    ld.add_action(declare_namespace_cmd)
    ld.add_action(declare_nav_to_pose_bt_cmd)
    ld.add_action(declare_use_namespace_cmd)
    ld.add_action(declare_slam_cmd)
    ld.add_action(declare_slam_map_file_cmd)
    ld.add_action(declare_slam_mode_cmd)
    ld.add_action(declare_map_yaml_cmd)
    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_params_file_cmd)
    ld.add_action(declare_autostart_cmd)
    ld.add_action(declare_use_composition_cmd)
    ld.add_action(declare_use_respawn_cmd)
    ld.add_action(declare_log_level_cmd)
    ld.add_action(declare_use_lidar_cmd)
    ld.add_action(declare_use_vesc_cmd)
    ld.add_action(declare_left_vesc_id_cmd)
    ld.add_action(declare_right_vesc_id_cmd)
    ld.add_action(declare_wheel_base_cmd)
    ld.add_action(declare_wheel_radius_cmd)
    ld.add_action(declare_gear_ratio_cmd)
    ld.add_action(declare_pub_odom_tf_cmd)
    ld.add_action(declare_urdf_cmd)
    ld.add_action(declare_use_navigation_cmd)
    ld.add_action(declare_use_isaac_ros_argus_cmd)
    ld.add_action(declare_use_isaac_ros_apriltag_cmd)
    ld.add_action(declare_use_isaac_ros_localization_cmd)
    ld.add_action(declare_use_docking_cmd)
    ld.add_action(declare_use_jetson_stats_cmd)
    ld.add_action(declare_controller_params_file_cmd)
    ld.add_action(declare_use_controller_params_file_cmd)
    # ld.add_action(declare_use_web_server_cmd)
    ld.add_action(declare_front_panel_serial_port_cmd)
    ld.add_action(declare_grid_occupancy_image_cmd)
    ld.add_action(declare_map_dir_cmd)
    ld.add_action(declare_map_name_cmd)
    ld.add_action(declare_stations_dir_cmd)
    ld.add_action(declare_station_database_name_cmd)

    ld.add_action(front_panel_node)
    ld.add_action(commander_node)

    return ld
