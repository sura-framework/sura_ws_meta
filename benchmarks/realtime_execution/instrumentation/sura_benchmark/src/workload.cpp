// Repeatable workload for SURA in simulation: the same sensor messages in every run, activation of
// the position control chain, and latency trials. It replaces the simulator, so no thruster moves.
//
//   workload <robot> <results.json> <seconds from start to the measurement> <measurement seconds>
//            <latency trials>
//
// It prints STEADY_START and STEADY_END around the measurement, for run_experiment.py.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <deque>
#include <fstream>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "controller_manager_msgs/srv/list_controllers.hpp"
#include "controller_manager_msgs/srv/switch_controller.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "geometry_msgs/msg/twist_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/battery_state.hpp"
#include "sensor_msgs/msg/fluid_pressure.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "sensor_msgs/msg/magnetic_field.hpp"
#include "sensor_msgs/msg/nav_sat_fix.hpp"
#include "sensor_msgs/msg/range.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_msgs/msg/float64_multi_array.hpp"
#include "sura_msgs/msg/navigator.hpp"
#include "sura_msgs/msg/sura_pose_command.hpp"

using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
using Pose = geometry_msgs::msg::PoseStamped;

namespace
{
constexpr double kDepthPa = 9777.0;  // 1 m of water. In simulation SURA expects gauge pressure.
constexpr double kStepPa = 500.0;      // About 5 cm.
// In the configuration of bigblue, position_hold writes to body_velocity, this one to depth_hold,
// and this one to body_force.
const std::vector<std::string> kChain = {
  "body_force", "depth_hold", "body_velocity", "position_hold"};

double ms(Clock::duration value) {return std::chrono::duration<double, std::milli>(value).count();}

// A signal watched during the latency trials: it finds the first sample that leaves the drift that
// the signal had before the trial.
class Watch
{
public:
  void sample(const std::vector<double> & values)
  {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto when = Clock::now();
    arrivals_.push_back(when);
    if (armed_ && !detected_ && values.size() == reference_.size()) {
      for (size_t i = 0; i < values.size(); ++i) {
        if (std::abs(values[i] - reference_[i]) > threshold_) {
          detected_ = true;
          detection_ = when;
          break;
        }
      }
    }
    history_.push_back({when, values});
    while (when - history_.front().first > 250ms) {
      history_.pop_front();
    }
  }

  bool arm()
  {
    std::lock_guard<std::mutex> lock(mutex_);
    if (history_.size() < 5) {
      return false;
    }
    reference_ = history_.back().second;
    // Drift expected during a trial: the change seen in the last 0.25 s.
    double drift = 0.0;
    for (const auto & [when, values] : history_) {
      for (size_t i = 0; i < reference_.size() && i < values.size(); ++i) {
        drift = std::max(drift, std::abs(values[i] - reference_[i]));
      }
    }
    threshold_ = 1.5 * drift + minimum;
    armed_ = true;
    detected_ = false;
    return true;
  }

  double latency(Clock::time_point start)  // Milliseconds, or NaN if there was no reaction.
  {
    std::lock_guard<std::mutex> lock(mutex_);
    armed_ = false;
    return detected_ ? ms(detection_ - start) : std::nan("");
  }

  std::vector<double> periods(Clock::time_point from, Clock::time_point to)
  {
    std::lock_guard<std::mutex> lock(mutex_);
    std::vector<double> result;
    for (size_t i = 1; i < arrivals_.size(); ++i) {
      if (arrivals_[i - 1] >= from && arrivals_[i] <= to) {
        result.push_back(ms(arrivals_[i] - arrivals_[i - 1]));
      }
    }
    return result;
  }

  size_t count()
  {
    std::lock_guard<std::mutex> lock(mutex_);
    return arrivals_.size();
  }

  double minimum{1e-6};

private:
  std::mutex mutex_;
  std::vector<Clock::time_point> arrivals_;
  std::deque<std::pair<Clock::time_point, std::vector<double>>> history_;
  std::vector<double> reference_;
  double threshold_{0.0};
  bool armed_{false};
  bool detected_{false};
  Clock::time_point detection_;
};

class Workload
{
public:
  explicit Workload(const std::string & robot)
  : node_(std::make_shared<rclcpp::Node>("sura_benchmark_workload")), base_("/" + robot + "/")
  {
    const auto qos = rclcpp::SensorDataQoS();
    const std::string sensors = base_ + "stonefish/sensors/";
    imu_ = node_->create_publisher<sensor_msgs::msg::Imu>(sensors + "imu", qos);
    mag_ = node_->create_publisher<sensor_msgs::msg::MagneticField>(sensors + "magnetometer", qos);
    pressure_ = node_->create_publisher<sensor_msgs::msg::FluidPressure>(sensors + "pressure", qos);
    dvl_ = node_->create_publisher<geometry_msgs::msg::TwistStamped>(sensors + "dvl", qos);
    altitude_ = node_->create_publisher<sensor_msgs::msg::Range>(sensors + "dvl_altitude", qos);
    gps_ = node_->create_publisher<sensor_msgs::msg::NavSatFix>(sensors + "gps", qos);
    battery_ = node_->create_publisher<sensor_msgs::msg::BatteryState>(sensors + "battery", qos);
    leak_ = node_->create_publisher<std_msgs::msg::Bool>(sensors + "leak", qos);
    setpoint_ = node_->create_publisher<Pose>(base_ + "controller/position_hold/setpoint", 10);
    intent_ = node_->create_publisher<sura_msgs::msg::SuraPoseCommand>(
      base_ + "controller/arbitrator/pose", 10);

    thrusters_sub_ = node_->create_subscription<std_msgs::msg::Float64MultiArray>(
      base_ + "controller/thruster_setpoints_sim", rclcpp::QoS(50),
      [this](const std_msgs::msg::Float64MultiArray::SharedPtr msg) {thrusters.sample(msg->data);});
    navigation_sub_ = node_->create_subscription<sura_msgs::msg::Navigator>(
      base_ + "navigator/navigation", rclcpp::QoS(50),
      [this](const sura_msgs::msg::Navigator::SharedPtr msg) {
        navigation.sample({msg->position.position.z});
      });
    navigation.minimum = 1e-5;

    // The position hold setpoint sent by the arbitrator, recognised by its position.
    rclcpp::SubscriptionOptions options;
    options.ignore_local_publications = true;
    routed_sub_ = node_->create_subscription<Pose>(
      base_ + "controller/position_hold/setpoint", 10,
      [this](const Pose::SharedPtr msg) {
        std::lock_guard<std::mutex> lock(routed_mutex_);
        if (routed_expected_ && std::abs(msg->pose.position.x - routed_x_) < 1e-9) {
          routed_expected_ = false;
          routed_at_ = Clock::now();
        }
      }, options);

    const std::string manager = base_ + "controller/controller_manager/";
    list_ = node_->create_client<controller_manager_msgs::srv::ListControllers>(
      manager + "list_controllers");
    switch_ = node_->create_client<controller_manager_msgs::srv::SwitchController>(
      manager + "switch_controller");
    // Not exactly 10 ms, as in real sensors: otherwise the phase with the EKF would be fixed.
    timer_ = node_->create_wall_timer(10100us, [this]() {tick();});
    spin_ = std::thread([this]() {rclcpp::spin(node_);});
  }

  ~Workload()
  {
    rclcpp::shutdown();
    spin_.join();
  }

  // Waits for the chain to be loaded and active. False if it does not happen in time.
  bool activate_chain(Clock::time_point limit)
  {
    while (Clock::now() < limit) {
      std::this_thread::sleep_for(200ms);
      if (!list_->service_is_ready() || navigation.count() < 10) {
        continue;
      }
      auto future = list_->async_send_request(
        std::make_shared<controller_manager_msgs::srv::ListControllers::Request>());
      if (future.wait_for(3s) != std::future_status::ready) {
        continue;
      }
      size_t inactive = 0, active = 0;
      const auto response = future.get();
      for (const auto & controller : response->controller) {
        if (std::find(kChain.begin(), kChain.end(), controller.name) != kChain.end()) {
          inactive += controller.state == "inactive";
          active += controller.state == "active";
        }
      }
      if (active == kChain.size()) {
        return true;
      }
      if (inactive == kChain.size()) {
        if (loaded_at == Clock::time_point{}) {
          loaded_at = Clock::now();
        }
        auto request = std::make_shared<controller_manager_msgs::srv::SwitchController::Request>();
        request->activate_controllers = kChain;
        request->strictness = request->STRICT;
        request->timeout = rclcpp::Duration(3s);
        switch_->async_send_request(request).wait_for(5s);
      }
    }
    return false;
  }

  // From a pose setpoint to the first change of the thrusters.
  double setpoint_trial(int trial)
  {
    if (!thrusters.arm()) {
      return std::nan("");
    }
    const auto start = Clock::now();
    setpoint_->publish(pose(trial % 2 ? 0.0 : 0.2));
    std::this_thread::sleep_for(200ms);
    return thrusters.latency(start);
  }

  // From an intent to the arbitrator until the arbitrator sends it to the controller.
  double arbitrator_trial(int trial)
  {
    const double x = 0.1 + 0.001 * (trial + 1);
    {
      std::lock_guard<std::mutex> lock(routed_mutex_);
      routed_x_ = x;
      routed_expected_ = true;
    }
    sura_msgs::msg::SuraPoseCommand message;
    message.header.stamp = node_->now();
    message.requester = "sura_benchmark";
    message.controller = "position_hold";
    message.priority = 50;
    message.pose = pose(x);
    const auto start = Clock::now();
    intent_->publish(message);
    // An intent lives 0.15 s in the arbitrator and its slowest version looks every 0.2 s, so it
    // is repeated, as a real requester does.
    for (int i = 0; i < 12; ++i) {
      std::this_thread::sleep_for(50ms);
      {
        std::lock_guard<std::mutex> lock(routed_mutex_);
        if (!routed_expected_) {
          return ms(routed_at_ - start);
        }
      }
      message.header.stamp = node_->now();
      intent_->publish(message);
    }
    return std::nan("");
  }

  // From a change of the pressure sensor to the navigation and to the thrusters.
  std::pair<double, double> sensor_trial(int trial)
  {
    if (!thrusters.arm() || !navigation.arm()) {
      return {std::nan(""), std::nan("")};
    }
    pressure_offset_ = trial % 2 ? 0.0 : kStepPa;
    {
      std::unique_lock<std::mutex> lock(step_mutex_);
      step_pending_ = true;
      step_done_.wait_for(lock, 1s, [this]() {return !step_pending_;});
    }
    std::this_thread::sleep_for(300ms);
    return {navigation.latency(step_at_), thrusters.latency(step_at_)};
  }

  Watch thrusters;
  Watch navigation;
  Clock::time_point loaded_at{};

private:
  Pose pose(double x)
  {
    Pose message;
    message.header.stamp = node_->now();
    message.header.frame_id = "world_ned";
    message.pose.position.x = x;
    message.pose.position.z = 1.0;
    message.pose.orientation.w = 1.0;
    return message;
  }

  void tick()  // About 100 Hz
  {
    const auto stamp = node_->now();
    const uint64_t i = count_++;

    sensor_msgs::msg::Imu imu;
    imu.header.stamp = stamp;
    imu.orientation.w = std::cos(1.57 / 2);  // The IMU is mounted on its side: robot level.
    imu.orientation.x = -std::sin(1.57 / 2);
    imu.linear_acceleration.z = -9.80665;
    imu_->publish(imu);

    sensor_msgs::msg::MagneticField mag;
    mag.header.stamp = stamp;
    mag.magnetic_field.x = 25e-6;
    mag.magnetic_field.z = 38e-6;
    mag_->publish(mag);

    sensor_msgs::msg::FluidPressure pressure;
    pressure.header.stamp = stamp;
    pressure.fluid_pressure = kDepthPa + pressure_offset_;
    {
      std::lock_guard<std::mutex> lock(step_mutex_);
      if (step_pending_) {
        step_pending_ = false;
        step_at_ = Clock::now();
        step_done_.notify_all();
      }
      pressure_->publish(pressure);
    }

    if (i % 10 == 0) {  // DVL at 10 Hz
      geometry_msgs::msg::TwistStamped twist;
      twist.header.stamp = stamp;
      dvl_->publish(twist);
      sensor_msgs::msg::Range range;
      range.header.stamp = stamp;
      range.range = 3.0;
      altitude_->publish(range);
    }
    if (i % 50 == 0) {  // GPS at 2 Hz, on the datum of the CIRTESU tank
      sensor_msgs::msg::NavSatFix fix;
      fix.header.stamp = stamp;
      fix.latitude = 39.9944;
      fix.longitude = -0.0741;
      gps_->publish(fix);
    }
    if (i % 100 == 0) {
      sensor_msgs::msg::BatteryState battery;
      battery.header.stamp = stamp;
      battery.voltage = 16.0;
      battery.current = 5.0;
      battery.percentage = 0.8;
      battery.present = true;
      battery_->publish(battery);
      leak_->publish(std_msgs::msg::Bool());
    }
  }

  rclcpp::Node::SharedPtr node_;
  std::string base_;
  rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr imu_;
  rclcpp::Publisher<sensor_msgs::msg::MagneticField>::SharedPtr mag_;
  rclcpp::Publisher<sensor_msgs::msg::FluidPressure>::SharedPtr pressure_;
  rclcpp::Publisher<geometry_msgs::msg::TwistStamped>::SharedPtr dvl_;
  rclcpp::Publisher<sensor_msgs::msg::Range>::SharedPtr altitude_;
  rclcpp::Publisher<sensor_msgs::msg::NavSatFix>::SharedPtr gps_;
  rclcpp::Publisher<sensor_msgs::msg::BatteryState>::SharedPtr battery_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr leak_;
  rclcpp::Publisher<Pose>::SharedPtr setpoint_;
  rclcpp::Publisher<sura_msgs::msg::SuraPoseCommand>::SharedPtr intent_;
  rclcpp::Subscription<std_msgs::msg::Float64MultiArray>::SharedPtr thrusters_sub_;
  rclcpp::Subscription<sura_msgs::msg::Navigator>::SharedPtr navigation_sub_;
  rclcpp::Subscription<Pose>::SharedPtr routed_sub_;
  rclcpp::Client<controller_manager_msgs::srv::ListControllers>::SharedPtr list_;
  rclcpp::Client<controller_manager_msgs::srv::SwitchController>::SharedPtr switch_;
  rclcpp::TimerBase::SharedPtr timer_;
  std::thread spin_;
  uint64_t count_{0};
  std::atomic<double> pressure_offset_{0.0};
  std::mutex step_mutex_;
  std::condition_variable step_done_;
  bool step_pending_{false};
  Clock::time_point step_at_;
  std::mutex routed_mutex_;
  double routed_x_{0.0};
  bool routed_expected_{false};
  Clock::time_point routed_at_;
};

void write_list(std::ofstream & file, const std::string & name, const std::vector<double> & values)
{
  file << ",\n  \"" << name << "\": [";
  for (size_t i = 0; i < values.size(); ++i) {
    file << (i ? ", " : "");
    if (std::isfinite(values[i])) {
      file << values[i];
    } else {
      file << "null";
    }
  }
  file << "]";
}
}  // namespace

int main(int argc, char ** argv)
{
  const auto begin = Clock::now();
  rclcpp::init(argc, argv);
  if (argc < 6) {
    std::fprintf(stderr, "usage: workload <robot> <file> <start s> <measure s> <trials>\n");
    return 2;
  }
  const auto measure_from = begin + std::chrono::duration_cast<Clock::duration>(
    std::chrono::duration<double>(std::stod(argv[3])));
  const auto measure_for = std::chrono::duration_cast<Clock::duration>(
    std::chrono::duration<double>(std::stod(argv[4])));
  const int trials = std::stoi(argv[5]);

  Workload workload(argv[1]);
  if (!workload.activate_chain(measure_from - 5s)) {
    std::fprintf(stderr, "The controllers were not active in time.\n");
    std::printf("FAILED\n");
    std::fflush(stdout);
    return 1;
  }
  const double active_ms = ms(Clock::now() - begin);

  std::this_thread::sleep_until(measure_from);
  const auto start = Clock::now();
  std::printf("STEADY_START\n");
  std::fflush(stdout);
  std::this_thread::sleep_for(measure_for);
  const auto end = Clock::now();
  std::printf("STEADY_END\n");
  std::fflush(stdout);

  // The pause before each trial changes, so that the trials fall in every phase of the loops.
  const auto pause = [](int trial) {
      std::this_thread::sleep_for(std::chrono::microseconds(450000 + 1370 * (trial * 37 % 101)));
    };
  std::vector<double> setpoint, arbitrator, navigation, thrusters;
  for (int i = 0; i < trials; ++i) {
    pause(i);
    setpoint.push_back(workload.setpoint_trial(i));
  }
  for (int i = 0; i < trials; ++i) {
    pause(i);
    arbitrator.push_back(workload.arbitrator_trial(i));
  }
  for (int i = 0; i < trials; ++i) {
    pause(i);
    const auto result = workload.sensor_trial(i);
    navigation.push_back(result.first);
    thrusters.push_back(result.second);
  }

  std::ofstream file(argv[2]);
  file << "{\n  \"loaded_ms\": " << ms(workload.loaded_at - begin)
       << ",\n  \"active_ms\": " << active_ms;
  write_list(file, "setpoint_to_thrusters_ms", setpoint);
  write_list(file, "arbitrator_ms", arbitrator);
  write_list(file, "pressure_to_navigation_ms", navigation);
  write_list(file, "pressure_to_thrusters_ms", thrusters);
  write_list(file, "navigation_period_ms", workload.navigation.periods(start, end));
  write_list(file, "thrusters_period_ms", workload.thrusters.periods(start, end));
  file << "\n}\n";
  return 0;
}
