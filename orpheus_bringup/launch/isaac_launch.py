import os

from ament_index_python.packages import get_package_share_directory
import launch 
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, GroupAction,
                            IncludeLaunchDescription, SetEnvironmentVariable)
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PythonExpression, TextSubstitution
from launch_ros.actions import Node, ComposableNodeContainer
from launch_ros.actions import PushRosNamespace, LoadComposableNodes
from launch_ros.descriptions import ParameterFile, ComposableNode
from nav2_common.launch import RewrittenYaml, ReplaceString


def generate_launch_description():
    bringup_dir = get_package_share_directory('orpheus_bringup')
    urdf_dir = get_package_share_directory('orpheus_description')

    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')
    autostart = LaunchConfiguration('autostart')
    use_composition = LaunchConfiguration('use_composition')
    use_respawn = LaunchConfiguration('use_respawn')
    log_level = LaunchConfiguration('log_level')
    urdf = LaunchConfiguration('urdf')
    camera_info_file = LaunchConfiguration('camera_info_file')

    declare_urdf_cmd = DeclareLaunchArgument(
        'urdf',
        default_value=os.path.join(urdf_dir, 'src', 'urdf', 'orpheus.xacro')
    )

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
        'use_composition', default_value='False',
        description='Whether to use composed bringup')

    declare_use_respawn_cmd = DeclareLaunchArgument(
        'use_respawn', default_value='True',
        description='Whether to respawn if a node crashes. Applied when composition is disabled.')

    declare_log_level_cmd = DeclareLaunchArgument(
        'log_level', default_value='info',
        description='log level')

    declare_camera_info_file_cmd = DeclareLaunchArgument(
        'camera_info_file', default_value=os.path.join('file://', bringup_dir, 'params', 'camera_info_720.yaml'))

    argus_mono_node = ComposableNode(
        name='argus_mono',
        package='isaac_ros_argus_camera',
        plugin='nvidia::isaac_ros::argus::ArgusMonoNode',
        remappings=[('left/image_raw', 'image_raw'), ('left/camera_info', 'camera_info')],
        parameters=[{
            'camera_id': 0,
            'camera_info_url': 'file:///workspaces/orpheus/src/ORPHEUS/orpheus_bringup/params/camera_info.yaml',
            'mode': 4,
            'camera_link_frame_name': 'imx219_lens_link',
            'optical_frame_name': 'optical_link',
        }],
    )
    
    rectify_node = ComposableNode(
        package='isaac_ros_image_proc',
        plugin='nvidia::isaac_ros::image_proc::RectifyNode',
        name='rectify',
        parameters=[{
            'output_width': 1280,
            'output_height': 720,
        }],
        remappings=[
            ('camera_info', '/camera_info'),
            ('image_raw', '/image_raw'),],
    )

    encoder_node = ComposableNode(
        name='encoder_node',
        package='isaac_ros_h264_encoder',
        plugin='nvidia::isaac_ros::h264_encoder::EncoderNode',
        parameters=[{
            'input_width': 1280,
            'input_height': 720,
        }],
        remappings=[
            ('image_raw', '/image_rect'),
            ('image_compressed', '/image_compressed')
        ]
    )

    argus_mono_container = ComposableNodeContainer(
        name='argus_mono_container',
        package='rclcpp_components',
        executable='component_container_mt',
        composable_node_descriptions=[argus_mono_node, rectify_node],
        namespace='',
        prefix=['taskset -c 3'],
        output='log',
        arguments=['--ros-args', '--log-level', 'info'],
    )

    ld = LaunchDescription()

    ld.add_action(declare_urdf_cmd)
    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_params_file_cmd)
    ld.add_action(declare_autostart_cmd)
    ld.add_action(declare_use_composition_cmd)
    ld.add_action(declare_use_respawn_cmd)
    ld.add_action(declare_log_level_cmd)
    ld.add_action(declare_camera_info_file_cmd)

    ld.add_action(argus_mono_container)

    return ld
