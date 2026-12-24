// Traffic of the distributed SURA, one role per computer. All roles share the clock of this PC, so
// the one-way latency is exact. Every message carries its creation time in the header.
//   netbench pi4 <seconds> <file>       navigation at 200 Hz; receives base commands and the pose
//   netbench pi5 <seconds>              answers each navigation with a base command (Task Priority)
//   netbench jetson <seconds> <W> <H> <channels> <Hz> <reliable 0|1>   images
//   netbench detector <seconds>         pose at 30 Hz, from its own process, as the ArUco detector
//   netbench viewer <seconds> <file> <reliable 0|1>       subscribes to the images
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/image.hpp"
using namespace std::chrono_literals;
int64_t now_ns() {timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000LL + t.tv_nsec;}
template<class M> int64_t created(const M & m) {return m.header.stamp.sec * 1000000000LL + m.header.stamp.nanosec;}
template<class M> void stamp(M & m, int64_t t) {m.header.stamp.sec = t / 1000000000LL; m.header.stamp.nanosec = t % 1000000000LL;}
int main(int argc, char ** argv)
{
  const std::string role = argv[1];
  const double seconds = std::atof(argv[2]);
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("netbench_" + role);
  const auto qos = rclcpp::QoS(1).reliable();
  const auto image_qos = [](bool reliable) {
      return reliable ? rclcpp::QoS(rclcpp::KeepLast(5)).reliable() : rclcpp::QoS(rclcpp::KeepLast(5)).best_effort();};
  std::vector<std::shared_ptr<void>> keep;
  std::ofstream out;
  std::thread worker;
  std::atomic<bool> stop{false};
  std::atomic<int64_t> sent{0};
  if (role == "pi4") {
    out.open(argv[3]);
    auto pub = node->create_publisher<nav_msgs::msg::Odometry>("navigation", qos);
    keep.push_back(node->create_subscription<geometry_msgs::msg::TwistStamped>("base_command", qos,
      [&](geometry_msgs::msg::TwistStamped::ConstSharedPtr m) {
        out << "loop " << created(*m) << ' ' << now_ns() << '\n';}));
    keep.push_back(node->create_subscription<geometry_msgs::msg::PoseStamped>("pose", qos,
      [&](geometry_msgs::msg::PoseStamped::ConstSharedPtr m) {
        out << "pose " << created(*m) << ' ' << now_ns() << '\n';}));
    worker = std::thread([&, pub] {
        nav_msgs::msg::Odometry m; m.header.frame_id = "world_ned"; m.child_frame_id = "base_link";
        int64_t next = now_ns();
        while (!stop) {next += 5000000; std::this_thread::sleep_for(std::chrono::nanoseconds(next - now_ns()));
          stamp(m, now_ns()); pub->publish(m); ++sent;}});
  } else if (role == "pi5") {
    auto pub = node->create_publisher<geometry_msgs::msg::TwistStamped>("base_command", qos);
    keep.push_back(node->create_subscription<nav_msgs::msg::Odometry>("navigation", qos,
      [pub](nav_msgs::msg::Odometry::ConstSharedPtr m) {
        geometry_msgs::msg::TwistStamped c; c.header = m->header; pub->publish(c);}));
  } else if (role == "jetson") {
    const int w = std::atoi(argv[3]), h = std::atoi(argv[4]), ch = std::atoi(argv[5]);
    const double hz = std::atof(argv[6]);
    if (hz > 0) {
      auto pub = node->create_publisher<sensor_msgs::msg::Image>("image", image_qos(std::atoi(argv[7])));
      worker = std::thread([&, pub, w, h, ch, hz] {
          sensor_msgs::msg::Image m; m.width = w; m.height = h; m.step = w * ch; m.encoding = ch == 4 ? "bgra8" : "rgb8";
          m.data.assign(size_t(w) * h * ch, 7);
          int64_t next = now_ns();
          while (!stop) {next += int64_t(1e9 / hz); const auto d = next - now_ns();
            if (d > 0) {std::this_thread::sleep_for(std::chrono::nanoseconds(d));} else {next = now_ns();}
            stamp(m, now_ns()); pub->publish(m); ++sent;}});
    }
  } else if (role == "detector") {
    auto pose = node->create_publisher<geometry_msgs::msg::PoseStamped>("pose", qos);
    worker = std::thread([&, pose] {
        geometry_msgs::msg::PoseStamped m; int64_t next = now_ns();
        while (!stop) {next += 33333333; std::this_thread::sleep_for(std::chrono::nanoseconds(next - now_ns()));
          stamp(m, now_ns()); pose->publish(m); ++sent;}});
  } else {
    out.open(argv[3]);
    keep.push_back(node->create_subscription<sensor_msgs::msg::Image>("image", image_qos(std::atoi(argv[4])),
      [&](sensor_msgs::msg::Image::ConstSharedPtr m) {out << "image " << created(*m) << ' ' << now_ns() << '\n';}));
  }
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  const auto end = now_ns() + int64_t(seconds * 1e9);
  while (rclcpp::ok() && now_ns() < end) {executor.spin_once(50ms);}
  stop = true;
  if (worker.joinable()) {worker.join();}
  if (out.is_open()) {out << "sent " << sent << " 0\n"; out.close();}
  std::printf("%s sent %ld\n", role.c_str(), long(sent));
  std::fflush(stdout);
  std::_Exit(0);
}
