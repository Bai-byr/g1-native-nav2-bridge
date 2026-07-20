import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    nav2_bringup_dir = get_package_share_directory('nav2_bringup')

    robot_data = os.path.join(os.environ.get('ROBOT_XJ_HOME', os.getcwd()), 'robot_data')

    use_sim_time = LaunchConfiguration('use_sim_time')
    map_yaml_path = LaunchConfiguration('map')
    nav2_param_path = LaunchConfiguration('params_file')
    publish_odom_tf = LaunchConfiguration('publish_odom_tf')
    wheel_command_topic = LaunchConfiguration('wheel_command_topic')
    map_to_odom_x = LaunchConfiguration('map_to_odom_x')
    map_to_odom_y = LaunchConfiguration('map_to_odom_y')
    map_to_odom_yaw = LaunchConfiguration('map_to_odom_yaw')

    urdf_model_path = os.path.join(robot_data, 'urdf', 'robot.urdf')

    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        arguments=[urdf_model_path],
        parameters=[{'use_sim_time': use_sim_time}],
        output='screen')

    # Nav2 drives the G1 through the direct wheel interface, which the vendor
    # runtime accepts only while its built-in navigation is in manual mode.
    g1_switch_nav_mode_manual_node = Node(
        package='robot_navigation',
        executable='g1_switch_nav_mode_auto',
        name='g1_switch_nav_mode_auto',
        output='screen',
        parameters=[{
            'transport': 'sdk',
            'service_name': '/hal/switch_nav_mode',
            'mode': 1,
            'retry_period_sec': 2.0,
            'max_attempts': 0,
        }])

    g1_position_to_odom_node = Node(
        package='robot_navigation',
        executable='g1_position_to_odom_node',
        name='g1_position_to_odom',
        output='screen',
        parameters=[{
            'position_source': 'sdk',
            'pose_fields': 'agv',
            'sdk_poll_rate_hz': 20.0,
            'min_position_confidence': 1.0,
            'input_topic': '/hal/position',
            'odom_topic': '/odom',
            'legacy_odom_topic': '',
            'odom_frame': 'odom',
            'base_frame': 'base_link',
            'publish_tf': publish_odom_tf,
        }])

    map_to_odom_tf_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='map_to_odom_static_tf',
        arguments=[map_to_odom_x, map_to_odom_y, '0', '0', '0', map_to_odom_yaw, 'map', 'odom'],
        output='screen')

    g1_front_laser_scan_node = Node(
        package='robot_navigation',
        executable='g1_front_laser_udp_scan_node',
        name='g1_front_laser_udp_scan',
        output='screen',
        parameters=[{
            'listen_ip': '0.0.0.0',
            'listen_port': 45557,
            'scan_topic': '/scan',
            'frame_id': 'laser',
            'angle_min': -2.35619449,
            'angle_max': 2.35619449,
            'range_min': 0.15,
            'range_max': 50.0,
            'scan_time': 1.0 / 15.0,
            'reverse': False,
        }])

    g1_cmd_vel_bridge_node = Node(
        package='robot_navigation',
        executable='g1_cmd_vel_cosine_bridge',
        name='g1_cmd_vel_bridge',
        output='screen',
        parameters=[{
            'input_topic': '/cmd_vel',
            'output_topic': wheel_command_topic,
            'max_linear_x': 0.20,
            'max_angular_z': 0.20,
            'command_rate_hz': 20.0,
            'command_timeout_sec': 0.25,
        }])

    nav2_bringup = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2_bringup_dir, 'launch', 'bringup_launch.py')),
        launch_arguments={
            'map': map_yaml_path,
            'use_sim_time': use_sim_time,
            'params_file': nav2_param_path,
            'use_composition': 'False',
        }.items())

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use simulation clock if true'),
        DeclareLaunchArgument(
            'map',
            default_value=os.path.join(robot_data, 'maps', 'map.yaml'),
            description='Full path to map file to load'),
        DeclareLaunchArgument(
            'params_file',
            default_value=os.path.join(robot_data, 'config', 'navigation.yaml'),
            description='Full path to Nav2 params file'),
        DeclareLaunchArgument(
            'publish_odom_tf',
            default_value='true',
            description=(
                'Publish odom->base_link from G1 built-in localization; '
                'map->odom uses the saved G1-map alignment'
            )),
        DeclareLaunchArgument(
            'map_to_odom_x',
            default_value='0.0',
            description='G1 .smap map to odom X offset (m)'),
        DeclareLaunchArgument(
            'map_to_odom_y',
            default_value='0.0',
            description='G1 .smap map to odom Y offset (m)'),
        DeclareLaunchArgument(
            'map_to_odom_yaw',
            default_value='0.0',
            description='G1 vendor map to exported Nav2 map yaw offset (rad)'),
        DeclareLaunchArgument(
            'wheel_command_topic',
            default_value='/mbc/wheel_command',
            description='G1 wheel command topic'),
        robot_state_publisher_node,
        g1_switch_nav_mode_manual_node,
        g1_position_to_odom_node,
        map_to_odom_tf_node,
        g1_front_laser_scan_node,
        g1_cmd_vel_bridge_node,
        nav2_bringup,
    ])
