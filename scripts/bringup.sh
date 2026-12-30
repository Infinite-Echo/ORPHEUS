#!/bin/bash
set -e

# Source ROS 2 and your workspace
source /opt/ros/humble/setup.bash

sudo rm -rf /tmp/isaac_ros_nitros/

unset FASTDDS_BUILTIN_TRANSPORTS
fastdds discovery -i 0 -t 100.75.134.71 -q 42100 &
FASTDDS_PID=$!

while ! ss -tnl | grep -q ":42100"; do
    echo "Waiting for Fast DDS to bind TCP port 42100..."
    sleep 0.5
done

sleep 2.0

echo "Fast DDS is ready. Starting ROS 2 launch file..."

# Start your ROS 2 launch file
export FASTDDS_BUILTIN_TRANSPORTS=LARGE_DATA
export ROS_DISCOVERY_SERVER=TCPv4:[100.75.134.71]:42100
cd /workspaces/orpheus/
source install/setup.bash
./src/ORPHEUS/scripts/set_permissions.sh
ros2 launch orpheus_bringup bringup_launch.py

# Optionally wait for DDS server to keep container alive
wait $FASTDDS_PID