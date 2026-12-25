// Stands for RViz in the ground station: it receives the raw image. viewer <file> <topic> <reliable>
#include <cstdio>
#include "rclcpp/rclcpp.hpp"
#include "aruco_opencv_msgs/msg/aruco_detection.hpp"
#include "sensor_msgs/msg/image.hpp"
int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  std::FILE * file = std::fopen(argv[1], "w");
  auto node = std::make_shared<rclcpp::Node>("viewer");
  auto qos = std::atoi(argv[3]) ? rclcpp::QoS(1).reliable() : rclcpp::QoS(1).best_effort();
  if (argc > 4) {  // The detections instead of the image.
    auto detections = node->create_subscription<aruco_opencv_msgs::msg::ArucoDetection>(argv[2], rclcpp::SensorDataQoS(),
      [&](aruco_opencv_msgs::msg::ArucoDetection::ConstSharedPtr m) {
        if (!m->markers.empty()) {std::fprintf(file, "image %ld %ld\n", std::chrono::duration_cast<std::chrono::nanoseconds>(
          std::chrono::system_clock::now().time_since_epoch()).count(), rclcpp::Time(m->header.stamp).nanoseconds());}
      });
    rclcpp::spin(node);
    std::fclose(file);
    return 0;
  }
  auto image = node->create_subscription<sensor_msgs::msg::Image>(argv[2], qos,
    [&](sensor_msgs::msg::Image::ConstSharedPtr m) {
      std::fprintf(file, "image %ld %ld\n", std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count(), rclcpp::Time(m->header.stamp).nanoseconds());
    });
  rclcpp::spin(node);
  std::fclose(file);
}
