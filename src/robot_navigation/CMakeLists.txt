cmake_minimum_required(VERSION 3.5)
project(robot_navigation)

find_package(ament_cmake REQUIRED)

# The G1 bridge is implemented by Python entry scripts. The proprietary GDK
# supplies a2d_sdk/genie_msgs at runtime, so no vendor binary is built here.
install(PROGRAMS
  scripts/g1_cmd_vel_cosine_bridge
  scripts/g1_front_laser_udp_scan_node
  scripts/g1_navigate_to_pose
  scripts/g1_position_to_odom_node
  scripts/g1_switch_nav_mode_auto
  DESTINATION lib/${PROJECT_NAME}
)

install(FILES
  launch/g1_navigation.launch.py
  DESTINATION share/${PROJECT_NAME}
)


ament_package()
