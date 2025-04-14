
import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
from launch_ros.descriptions import ParameterFile
from nav2_common.launch import HasNodeParams, RewrittenYaml


def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time')
    slam_params_file = LaunchConfiguration('slam_params_file')
    slam_map_file = LaunchConfiguration('slam_map_file')
    slam_mode = LaunchConfiguration('slam_mode')

    param_substitutions = {
        'mode' : slam_mode,
        }

    configured_params = ParameterFile(
        RewrittenYaml(
            source_file=slam_params_file,
            root_key=None,
            param_rewrites=param_substitutions,
            convert_types=True),
        allow_substs=True)

    declare_slam_map_file_cmd = DeclareLaunchArgument(
        'slam_map_file',
        default_value=''
    )

    declare_slam_mode_cmd = DeclareLaunchArgument(
        'slam_mode',
        default_value='mapping'
    )

    declare_use_sim_time_argument = DeclareLaunchArgument(
        'use_sim_time',
        default_value='true',
        description='Use simulation/Gazebo clock')
    declare_slam_params_file_cmd = DeclareLaunchArgument(
        'slam_params_file',
        default_value=os.path.join(get_package_share_directory("slam_toolbox"),
                                   'config', 'mapper_params_localization.yaml'),
        description='Full path to the ROS2 parameters file to use for the slam_toolbox node')

    # start_localization_slam_toolbox_node = Node(
    #     parameters=[
    #       configured_params,
    #       {'map_file_name': slam_map_file,
    #       'use_sim_time': use_sim_time,},
    #     ],
    #     package='slam_toolbox',
    #     executable='localization_slam_toolbox_node',
    #     name='slam_toolbox',
    #     output='screen')
    
    start_async_slam_toolbox_node = Node(
        parameters=[
          configured_params,
          {'map_file_name': slam_map_file,
          'use_sim_time': use_sim_time,},
        ],
        package='slam_toolbox',
        prefix=['taskset -c 4'],
        executable='async_slam_toolbox_node',
        name='slam_toolbox',
        output='screen')

    ld = LaunchDescription()

    ld.add_action(declare_use_sim_time_argument)
    ld.add_action(declare_slam_map_file_cmd)
    ld.add_action(declare_slam_mode_cmd)
    ld.add_action(declare_slam_params_file_cmd)
    # ld.add_action(start_localization_slam_toolbox_node)
    ld.add_action(start_async_slam_toolbox_node)

    return ld