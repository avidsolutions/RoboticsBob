#!/usr/bin/env python3
"""ROS state observer. This node only subscribes and logs."""

import math
import time

LIMITS = {
    "shoulder": (-2.6, 2.6),
    "elbow": (0.15, 2.75),
    "lift": (0.0, 0.04),
    "gripper": (0.0, 0.032),
}


def assess(names, positions):
    if len(names) != len(positions) or len(set(names)) != len(names):
        return "HOLD inconsistent joint array"
    values = dict(zip(names, positions))
    for axis, (lo, hi) in LIMITS.items():
        v = values.get(axis)
        if v is None or not math.isfinite(v) or not lo <= v <= hi:
            return "HOLD invalid " + axis
    return "REVIEW mock positions within declared bounds"


def main():
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import JointState

    class Observer(Node):
        def __init__(self):
            super().__init__("picoscara_observer")
            self.last = None
            self.state = "HOLD no joint state"
            self.create_subscription(
                JointState, "joint_states", self.observe, qos_profile_sensor_data
            )
            self.create_timer(1.0, self.report)

        def observe(self, msg):
            self.last = time.monotonic()
            state = assess(msg.name, msg.position)
            if state.startswith("HOLD"):
                self.get_logger().error(state)
            self.state = state

        def report(self):
            if self.last is not None and time.monotonic() - self.last > 0.5:
                self.state = "HOLD subscriber timeout"
            self.get_logger().info(self.state)

    rclpy.init()
    observer = Observer()
    try:
        rclpy.spin(observer)
    finally:
        observer.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
