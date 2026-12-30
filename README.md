# ORPHEUS

ORPHEUS is a low-cost autonomous delivery robot developed as part of my team's undergraduate senior capstone project at the University of Nebraska-Lincoln. The robot runs ROS 2 on an NVIDIA Jetson Orin Nano and supports autonomous navigation, obstacle avoidance, docking and charging, and remote operation through a web interface. The robot was tested with payloads up to 50 lbs.

| Autonomous Navigation | Autonomous Docking and Charging |
| :---: | :---: |
| https://github.com/user-attachments/assets/c1b3a7f0-7ee2-4022-a235-49d52edcd8fb | https://github.com/user-attachments/assets/01453729-8f40-441e-bf6e-f16260216bd1 |

## Software

- Ubuntu 22.04 with PREEMPT_RT
- ROS 2 Humble
- NVIDIA Isaac ROS 3.1
- Nav2
- SLAM Toolbox
- Gazebo
- Docker

The Nav2 controller runs at 30 Hz with soft real-time scheduling enabled. CPU affinity is used to distribute workloads across the six CPU cores of the Orin Nano.

## Setup

Set up the Isaac ROS 3.1 development environment on the Jetson. ORPHEUS uses a separate ROS 2 workspace alongside the Isaac ROS workspace.

```bash
mkdir -p ~/workspaces/orpheus/src
cd ~/workspaces/orpheus/src

git clone https://github.com/Infinite-Echo/ORPHEUS.git
git clone https://github.com/Slamtec/sllidar_ros2.git
```

The `ros2_vesc` package is also required for communicating with the motor controllers over CAN and should be placed in the same workspace.

Copy the included Isaac ROS configuration file:

```bash
cp ORPHEUS/configs/.isaac_ros_common-config ~/
```

The custom Dockerfile in `docker/` extends the Isaac ROS Humble image with the dependencies required by ORPHEUS.

## Building

Start the Isaac ROS development container with the ORPHEUS workspace mounted:

```bash
cd ~/workspaces/isaac_ros-dev/src/isaac_ros_common

./scripts/run_dev.sh -a \
    "--mount type=bind,src=$HOME/workspaces/orpheus,dst=/workspaces/orpheus"
```

Inside the container:

```bash
cd /workspaces/orpheus
source /opt/ros/humble/setup.bash

colcon build --symlink-install
source install/setup.bash
```

## Bringup

Enable the CAN interface on the Jetson:

```bash
sudo ip link set can0 up type can bitrate 500000
```

ORPHEUS includes a modified version of the Isaac ROS `run_dev.sh` script which configures the real-time scheduling permissions and starts the robot automatically.

After building the workspace, replace the original Isaac ROS startup script with the one provided in `scripts/`. Update the paths, network addresses, and device names as necessary for your setup.

The robot can also be launched manually from inside the container:

```bash
cd /workspaces/orpheus
source install/setup.bash

ros2 launch orpheus_bringup bringup_launch.py
```

To view the available launch arguments:

```bash
ros2 launch orpheus_bringup bringup_launch.py --show-args
```

The web interface is available at `http://<robot-ip>:5000`.

## Simulation

A Gazebo simulation of the robot is included for testing navigation and docking without the physical robot.

```bash
ros2 launch orpheus_bringup simulation_bringup.launch.py
```

## Repository Structure

| Package | Description |
| --- | --- |
| `orpheus_bringup` | Launch files, maps, and configuration |
| `orpheus_description` | Robot URDF and meshes |
| `orpheus_commander` | Web interface, front panel, and robot control |
| `orpheus_localization` | AprilTag-based localization |
| `orpheus_docking` | Autonomous docking |
| `orpheus_charging_station` | Charging station description and simulation |
| `orpheus_gazebo` | Gazebo integration |

## Note

This repository is no longer actively maintained. The bringup instructions are provided for reference and may require modification for different hardware or software versions.
