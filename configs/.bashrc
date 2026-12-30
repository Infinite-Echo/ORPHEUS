export ISAAC_ROS_WS=/home/orpheus/workspaces/isaac_ros-dev/
source /opt/ros/humble/setup.bash
export PATH_TO_ISAAC_ROS_COMMON=/home/orpheus/workspaces/isaac_ros-dev//src/isaac_ros_common/
alias start_can='sudo ip link set can0 up type can bitrate 500000'
alias enter_orpheus_docker='cd ${ISAAC_ROS_WS}/src/isaac_ros_common && ./scripts/run_dev.sh -a "--mount type=bind,src=/home/orpheus/workspaces/orpheus,dst=/workspaces/orpheus"'
alias start_gui='sudo systemctl start graphical.target'
alias super_dds='export FASTRTPS_DEFAULT_PROFILES_FILE=/path/to/fastdds_super_client.xml'
alias enter_test_docker='cd ${ISAAC_ROS_WS}/src/isaac_ros_common && ./scripts/run_test.sh -a "--mount type=bind,src=/home/orpheus/workspaces/orpheus,dst=/workspaces/orpheus"'
