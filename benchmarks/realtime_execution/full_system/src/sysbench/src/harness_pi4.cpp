// Writes down what reaches the Pi 4 and what goes to its thrusters. harness_pi4 <file> <robot>
#include <cstdio>
#include "geometry_msgs/msg/pose_with_covariance_stamped.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float64_multi_array.hpp"
#include "sura_msgs/msg/navigator.hpp"
int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  std::FILE * file = std::fopen(argv[1], "w");
  static char buffer[1 << 20];
  std::setvbuf(file, buffer, _IOFBF, sizeof(buffer));
  const std::string base = std::string("/") + argv[2] + "/";
  auto node = std::make_shared<rclcpp::Node>("harness_pi4");
  const auto now = [] {
      return std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
    };
  auto thrusters = node->create_subscription<std_msgs::msg::Float64MultiArray>(
    base + "controller/thruster_setpoints_sim", 50, [&](std_msgs::msg::Float64MultiArray::ConstSharedPtr m) {
      std::fprintf(file, "thr %ld", now());
      for (double v : m->data) {std::fprintf(file, " %.9g", v);}
      std::fputc('\n', file);
    });
  auto command = node->create_subscription<geometry_msgs::msg::Twist>(
    base + "controller/body_velocity/setpoint", 50, [&](geometry_msgs::msg::Twist::ConstSharedPtr m) {
      std::fprintf(file, "cmd %ld %.9g %.9g %.9g %.9g %.9g %.9g\n", now(), m->linear.x, m->linear.y,
        m->linear.z, m->angular.x, m->angular.y, m->angular.z);
    });
  auto pose = node->create_subscription<geometry_msgs::msg::PoseWithCovarianceStamped>(
    base + "sensors/aruco/pose_enu", 50, [&](geometry_msgs::msg::PoseWithCovarianceStamped::ConstSharedPtr m) {
      std::fprintf(file, "pose %ld %ld\n", now(), rclcpp::Time(m->header.stamp).nanoseconds());
    });
  rclcpp::spin(node);
  std::fclose(file);
}
