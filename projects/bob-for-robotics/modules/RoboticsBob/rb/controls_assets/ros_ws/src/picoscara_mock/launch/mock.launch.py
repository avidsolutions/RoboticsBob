"""ROS 2 Jazzy smoke test for a disposable, isolated, device-free machine."""

import hashlib
import os
from pathlib import Path
from xml.etree import ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    if (
        os.getenv("ROS_DISTRO"),
        os.getenv("ROS_DOMAIN_ID"),
        os.getenv("ROS_AUTOMATIC_DISCOVERY_RANGE"),
    ) != ("jazzy", "87", "LOCALHOST"):
        raise RuntimeError(
            "Use a disposable, isolated Jazzy host, domain 87 and local discovery"
        )
    config = Path(get_package_share_directory("picoscara_mock")) / "config"
    data = (config / "picoscara.urdf").read_bytes()
    if (
        hashlib.sha256(data).hexdigest()
        != (config / "model.sha256").read_text().strip()
    ):
        raise RuntimeError("Unexpected model revision")
    root = ET.fromstring(data)
    if [p.text for p in root.iter("plugin")] != ["mock_components/GenericSystem"]:
        raise RuntimeError("Only the compiled mock configuration is allowed")
    params = str(config / "controllers.yaml")
    return LaunchDescription(
        [
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                parameters=[{"robot_description": data.decode("utf-8")}],
            ),
            Node(
                package="controller_manager",
                executable="ros2_control_node",
                parameters=[params],
            ),
            Node(
                package="controller_manager",
                executable="spawner",
                arguments=[
                    "joint_state_broadcaster",
                    "--controller-manager-timeout",
                    "30",
                ],
            ),
            Node(
                package="controller_manager",
                executable="spawner",
                arguments=[
                    "simulated_arm",
                    "--param-file",
                    params,
                    "--inactive",
                    "--controller-manager-timeout",
                    "30",
                ],
            ),
            Node(package="picoscara_mock", executable="observe.py", output="screen"),
        ]
    )
