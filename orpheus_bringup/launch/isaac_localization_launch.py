import os

from ament_index_python.packages import get_package_share_directory
import launch 
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, GroupAction,
                            IncludeLaunchDescription, SetEnvironmentVariable)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PythonExpression
from launch_ros.actions import Node, ComposableNodeContainer
from launch_ros.actions import PushRosNamespace
from launch_ros.descriptions import ParameterFile, ComposableNode
from nav2_common.launch import RewrittenYaml, ReplaceString

def generate_launch_description():
    bringup_dir = get_package_share_directory('orpheus_bringup')

    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')
    use_composition = LaunchConfiguration('use_composition')
    log_level = LaunchConfiguration('log_level')
    map_file = LaunchConfiguration('map_file')
    grid_occupancy_image = LaunchConfiguration('grid_occupancy_image')
    
    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='False',
        description='Use simulation (Gazebo) clock if true')

    declare_params_file_cmd = DeclareLaunchArgument(
        'params_file',
        default_value=os.path.join(bringup_dir, 'params', 'orpheus_nav2_params.yaml'),
        description='Full path to the ROS2 parameters file to use for all launched nodes')
    
    declare_use_composition_cmd = DeclareLaunchArgument(
        'use_composition', default_value='True',
        description='Whether to use composed bringup')

    declare_log_level_cmd = DeclareLaunchArgument(
        'log_level', default_value='info',
        description='log level')
    
    declare_map_file_cmd = DeclareLaunchArgument(
        'map_file',
        default_value=os.path.join(bringup_dir, 'maps', 'capstone_room_apr22', 'capstone_room_apr22.yaml'))
    
    declare_grid_occupancy_image_cmd = DeclareLaunchArgument(
        'grid_occupancy_image', default_value='capstone_room_apr22.png',
    )
    
    occupancy_grid_localizer_node = ComposableNode(
            package='isaac_ros_occupancy_grid_localizer',
            plugin='nvidia::isaac_ros::occupancy_grid_localizer::OccupancyGridLocalizerNode',
            name='occupancy_grid_localizer',
            parameters=[{
                'use_sim_time': use_sim_time,
                'loc_result_frame': 'map',
                'map_yaml_path': map_file,
                'image': grid_occupancy_image,
                'origin': [-5.9, -6.11, 0.0],
            }],
            # remappings=[('localization_result', '/initialpose')]
            )

    laserscan_to_flatscan_node = ComposableNode(
        package='isaac_ros_pointcloud_utils',
        plugin='nvidia::isaac_ros::pointcloud_utils::LaserScantoFlatScanNode',
        name='laserscan_to_flatscan',
        parameters=[{
                'use_sim_time': use_sim_time,
        }],
        # remappings=[('flatscan', '/flatscan_localization')],
        )

    occupancy_grid_localizer_container = ComposableNodeContainer(
        package='rclcpp_components',
        name='occupancy_grid_localizer_container',
        namespace='',
        executable='component_container_mt',
        composable_node_descriptions=[
            occupancy_grid_localizer_node,
            laserscan_to_flatscan_node
        ],
        prefix=['taskset -c 5'],
        output='screen'
    )

    ld = LaunchDescription()

    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_params_file_cmd)
    ld.add_action(declare_use_composition_cmd)
    ld.add_action(declare_log_level_cmd)
    ld.add_action(declare_map_file_cmd)
    ld.add_action(declare_grid_occupancy_image_cmd)
    ld.add_action(occupancy_grid_localizer_container)

    return ld