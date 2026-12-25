// The two Alpha arms, simulated at the other end of their serial lines, and the measurements of the
// Pi 5. harness_pi5 <file> <joint states topic> <task priority prefix> <trials> <usb latency ms>
//
// The wire carries 115200 baud each way. The position of every joint is a slow ramp of the time, so
// the age of what the controller reads is known. The arms do not move with the commands.
#include <fcntl.h>
#include <pthread.h>
#include <pty.h>
#include <sys/mman.h>
#include <termios.h>
#include <unistd.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <deque>
#include <mutex>
#include <thread>
#include "alpha_driver/packet.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "sura_msgs/msg/navigator.hpp"
#include "shared.hpp"
#include "task_priority_kinematic_control/msg/task_state.hpp"
using namespace std::chrono;
using alpha::driver::Packet; using alpha::driver::PacketId; using alpha::driver::DeviceId;
int64_t now() {return duration_cast<nanoseconds>(system_clock::now().time_since_epoch()).count();}
constexpr double kBase[5] = {0.005, 1.6, 1.3, 1.3, 1.6};  // Jaws, end effector, elbow, shoulder, base.
constexpr double kPeriod = 8.0, kTravel = 0.04;
std::FILE * file; std::mutex file_mutex;
int64_t origin;
float position(int joint) {return joint ? float(kBase[joint] + kTravel * std::fmod((now() - origin) * 1e-9, kPeriod) / kPeriod) : 5.0F;}

void arm(int master, int index, Wire * wire, double latency)
{
  pthread_setname_np(pthread_self(), "arm");
  std::vector<unsigned char> in; std::deque<unsigned char> out, usb;
  const double bytes_per_ns = 11520e-9;
  double credit_in = 0, credit_out = 0;
  int64_t last = now(), flushed = last, beat = last;
  auto tick = steady_clock::now();
  const auto send = [&](PacketId id, DeviceId device, std::vector<unsigned char> data) {
      for (unsigned char b : Packet(id, device, data).encode()) {out.push_back(b);}
    };
  const auto number = [](float v) {std::vector<unsigned char> d(4); std::memcpy(d.data(), &v, 4); return d;};
  out.push_back(0);
  while (rclcpp::ok()) {
    std::this_thread::sleep_until(tick += 500us);
    const int64_t t = now();
    credit_in = std::min(credit_in + (t - last) * bytes_per_ns, 64.0);
    credit_out = std::min(credit_out + (t - last) * bytes_per_ns, 64.0);
    last = t;
    unsigned char chunk[64];
    if (credit_in >= 1) {
      const ssize_t n = read(master, chunk, int(credit_in));
      if (n > 0) {
        credit_in -= n; wire->consumed += n;
        for (int i = 0; i < n; ++i) {
          in.push_back(chunk[i]);
          if (chunk[i]) {continue;}
          try {
            const Packet p = Packet::decode(in);
            const int joint = int(p.getDeviceId()) - 1;
            // Assumption: an arm that already has 25 answers waiting ignores new requests.
            if (p.getPacketId() == PacketId::kRequest && joint >= 0 && joint < 5 && out.size() < 256) {
              for (unsigned char what : p.getData()) {
                if (PacketId(what) == PacketId::kPosition) {send(PacketId::kPosition, p.getDeviceId(), number(position(joint)));}
                if (PacketId(what) == PacketId::kVelocity) {send(PacketId::kVelocity, p.getDeviceId(), number(0.0F));}
              }
            } else if (p.getPacketId() == PacketId::kVelocity && p.getData().size() == 4) {
              float v; std::memcpy(&v, p.getData().data(), 4);
              std::lock_guard lock(file_mutex);
              std::fprintf(file, "arm %ld %d %d %.7g\n", t, index, joint, v);
            }
          } catch (const std::exception &) {
          }
          in.clear();
        }
      }
    }
    if (t - beat > 500000000) {beat = t; send(PacketId::kModelNumber, DeviceId::kRotateBase, {1});}
    while (credit_out >= 1 && !out.empty()) {usb.push_back(out.front()); out.pop_front(); credit_out -= 1;}
    // The adapter gives the bytes to the computer when it has 62 or when its latency timer ends.
    if (!usb.empty() && (usb.size() >= 62 || t - flushed >= latency * 1e6)) {
      std::vector<unsigned char> block(usb.begin(), usb.end());
      if (write(master, block.data(), block.size()) > 0) {usb.clear();}
      flushed = t;
    } else if (usb.empty()) {flushed = t;}
  }
}

int main(int argc, char ** argv)
{
  origin = now();
  rclcpp::init(argc, argv);
  file = std::fopen(argv[1], "w");
  static char buffer[1 << 20];
  std::setvbuf(file, buffer, _IOFBF, sizeof(buffer));
  const std::string prefix = argv[3]; const int trials = std::atoi(argv[4]); const double latency = std::atof(argv[5]);
  std::fprintf(file, "origin %ld\n", origin);
  const int shm = shm_open(kWireName, O_RDWR | O_CREAT, 0666);
  if (ftruncate(shm, 2 * sizeof(Wire))) {return 1;}
  auto * wires = static_cast<Wire *>(mmap(nullptr, 2 * sizeof(Wire), PROT_READ | PROT_WRITE, MAP_SHARED, shm, 0));
  std::memset(static_cast<void *>(wires), 0, 2 * sizeof(Wire));
  std::vector<std::thread> threads; const char * names[] = {"/tmp/alpha_left", "/tmp/alpha_right"};
  for (int i = 0; i < 2; ++i) {
    int master, slave; char name[64]; termios raw{}; cfmakeraw(&raw);
    openpty(&master, &slave, name, &raw, nullptr);
    fcntl(master, F_SETFL, O_NONBLOCK);
    unlink(names[i]); if (symlink(name, names[i])) {return 1;}
    threads.emplace_back(arm, master, i, &wires[i], latency);
  }
  auto node = std::make_shared<rclcpp::Node>("harness_pi5");
  auto joints = node->create_subscription<sensor_msgs::msg::JointState>(argv[2], rclcpp::SensorDataQoS(),
    [&](sensor_msgs::msg::JointState::ConstSharedPtr m) {
      std::lock_guard lock(file_mutex);
      std::fprintf(file, "js %ld %ld", now(), rclcpp::Time(m->header.stamp).nanoseconds());
      for (size_t i = 0; i < m->name.size() && i < m->position.size(); ++i) {
        if (m->name[i].find("axis_e") != std::string::npos) {std::fprintf(file, " %.8f", m->position[i]);}
      }
      std::fputc('\n', file);
    });
  auto nav = node->create_subscription<sura_msgs::msg::Navigator>("/bluerov/navigator/navigation", 50,
    [&](sura_msgs::msg::Navigator::ConstSharedPtr m) {
      std::lock_guard lock(file_mutex);
      (void)m; std::fprintf(file, "nav %ld\n", now());
    });
  // Without the Pi 4, somebody has to send the navigation.
  auto fake = node->create_publisher<sura_msgs::msg::Navigator>("/bluerov/navigator/navigation", 10);
  rclcpp::TimerBase::SharedPtr timer;
  if (std::getenv("FAKE_NAV")) {
    timer = node->create_wall_timer(5ms, [&] {
        sura_msgs::msg::Navigator m; m.position.orientation.w = 1.0; m.position.position.z = 1.0; fake->publish(m);
      });
  } else {fake.reset();}
  std::mutex pose_mutex; geometry_msgs::msg::Pose pose; bool known = false;
  auto state = node->create_subscription<task_priority_kinematic_control::msg::TaskState>(
    prefix + "/tasks/left_pose/state", 5, [&](task_priority_kinematic_control::msg::TaskState::ConstSharedPtr m) {
      std::lock_guard lock(pose_mutex); if (m->has_frame_pose && !known) {pose = m->frame_pose; known = true;}
    });
  auto target = node->create_publisher<geometry_msgs::msg::PoseStamped>(prefix + "/tasks/left_pose/target", 1);
  std::thread steps([&] {
      std::string line;
      std::getchar();  // The runner says when.
      for (int i = 0; i < trials && rclcpp::ok(); ++i) {
        std::this_thread::sleep_for(microseconds(400000 + 1370 * (i * 37 % 101)));
        geometry_msgs::msg::PoseStamped m;
        {std::lock_guard lock(pose_mutex); if (!known) {continue;} m.pose = pose;}
        m.header.frame_id = "world_ned"; m.header.stamp = node->now();
        m.pose.position.y += i % 2 ? 0.0 : 0.03; m.pose.position.x += i % 2 ? 0.0 : 0.03;
        {std::lock_guard lock(file_mutex); std::fprintf(file, "step %ld\n", now());}
        target->publish(m);
      }
    });
  rclcpp::spin(node);
  for (auto & t : threads) {t.join();}
  steps.detach();
  std::fclose(file);
  std::_Exit(0);
}
