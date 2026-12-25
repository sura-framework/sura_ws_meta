"""Jetson: camera and ArUco detector. mode: separate, container or ipc (one process, images by pointer)."""
import os
from launch import LaunchDescription
from launch_ros.actions import ComposableNodeContainer, Node
from launch_ros.descriptions import ComposableNode
mode, qos = os.environ["JETSON_MODE"], int(os.environ.get("JETSON_RELIABLE", 1))
zed = dict(namespace="bluerov/down_camera", parameters=[{"best_effort": not qos, "rate": float(os.environ.get("JETSON_HZ", 30)),
      "width": int(os.environ.get("JETSON_W", 1280)), "height": int(os.environ.get("JETSON_H", 720))}])
tracker = dict(namespace="bluerov/down_camera", name="aruco_tracker", parameters=[
    os.path.expanduser("~/ws/src/sura_cameras/config/down_camera/aruco_tracker.yaml"),
    {"cam_base_topic": "zed_node/rgb/image_rect_color", "image_sub_compressed": False,
     "image_sub_qos.reliability": 1 if qos else 2}])
def generate_launch_description():
    if mode == "separate":
        return LaunchDescription([Node(package="sysbench", executable="fake_zed_node", output="screen", **zed),
                                  Node(package="aruco_opencv", executable="aruco_tracker_autostart", output="screen", **tracker)])
    extra = [{"use_intra_process_comms": mode == "ipc"}]
    return LaunchDescription([ComposableNodeContainer(name="perception", namespace="bluerov", package="rclcpp_components",
        executable="component_container_mt", output="screen", composable_node_descriptions=[
            ComposableNode(package="sysbench", plugin="sysbench::FakeZed", extra_arguments=extra, **zed),
            ComposableNode(package="aruco_opencv", plugin="aruco_opencv::ArucoTrackerAutostart", extra_arguments=extra, **tracker)])])
