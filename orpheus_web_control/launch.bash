#!/bin/bash
# Source ROS2
source /opt/ros/humble/setup.bash
# Start ROS2 node
python3 ros2_publisher.py &

# Start Flask server
python3 app.py
