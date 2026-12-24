// Records the timing of every cycle of ros2_control_node without changing SURA.
//
// It is loaded with LD_PRELOAD and wraps ControllerManager::read/update/write and the sleep of the
// control loop. Each cycle is one Record in a file of SURA_PROBE_FILE, already in memory, so the
// probe does not allocate, lock or write to disk inside the loop. Only the thread that calls
// ControllerManager::read is recorded.
#include <dlfcn.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

#include "rclcpp/clock.hpp"

namespace
{
struct Record  // Nanoseconds. Read by analysis/loop.py: keep both in step.
{
  int64_t deadline;     // When the cycle had to start (monotonic), 0 if unknown.
  int64_t wake;         // When the thread left the sleep.
  int64_t read_start;
  int64_t read_end;
  int64_t update_start;
  int64_t update_end;
  int64_t write_start;
  int64_t write_end;
  int64_t cpu_wake;     // CPU time of the thread at wake and at write_end.
  int64_t cpu_end;
};

struct Header
{
  char magic[8];
  int64_t record_size;
  int64_t capacity;
  std::atomic<int64_t> count;
};

int64_t now(clockid_t clock)
{
  timespec value;
  clock_gettime(clock, &value);
  return value.tv_sec * 1000000000LL + value.tv_nsec;
}

Header * header = nullptr;
Record * records = nullptr;
Record current{};
thread_local bool is_control_thread = false;

void open_file()
{
  const char * path = std::getenv("SURA_PROBE_FILE");
  if (path == nullptr) {
    return;
  }
  const char * text = std::getenv("SURA_PROBE_CYCLES");
  const int64_t capacity = text != nullptr ? std::atoll(text) : 1000000;
  const size_t size = sizeof(Header) + capacity * sizeof(Record);
  const int file = open(path, O_RDWR | O_CREAT | O_TRUNC, 0644);
  if (file < 0 || ftruncate(file, size) != 0) {
    std::perror("[loop_probe] cannot create the file");
    return;
  }
  void * memory =
    mmap(nullptr, size, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_POPULATE, file, 0);
  close(file);
  if (memory == MAP_FAILED) {
    std::perror("[loop_probe] cannot map the file");
    return;
  }
  records = reinterpret_cast<Record *>(static_cast<char *>(memory) + sizeof(Header));
  auto * value = static_cast<Header *>(memory);
  value->record_size = sizeof(Record);
  value->capacity = capacity;
  value->count = 0;
  __builtin_memcpy(value->magic, "SURALP1", 8);
  header = value;
}

__attribute__((constructor)) void load() {open_file();}

void after_sleep(int64_t late)
{
  if (is_control_thread) {
    current.wake = now(CLOCK_MONOTONIC);
    current.cpu_wake = now(CLOCK_THREAD_CPUTIME_ID);
    current.deadline = current.wake - late;
  }
}

template<typename Function>
Function next(const char * name)
{
  return reinterpret_cast<Function>(dlsym(RTLD_NEXT, name));
}

using Step = void (*)(void *, const void *, const void *);
using Update = int (*)(void *, const void *, const void *);
}  // namespace

extern "C" {

// void ControllerManager::read(const rclcpp::Time &, const rclcpp::Duration &)
void _ZN18controller_manager17ControllerManager4readERKN6rclcpp4TimeERKNS1_8DurationE(
  void * self, const void * time, const void * period)
{
  static const auto real = next<Step>(
    "_ZN18controller_manager17ControllerManager4readERKN6rclcpp4TimeERKNS1_8DurationE");
  is_control_thread = true;
  current.read_start = now(CLOCK_MONOTONIC);
  real(self, time, period);
  current.read_end = now(CLOCK_MONOTONIC);
}

// controller_interface::return_type ControllerManager::update(...)
int _ZN18controller_manager17ControllerManager6updateERKN6rclcpp4TimeERKNS1_8DurationE(
  void * self, const void * time, const void * period)
{
  static const auto real = next<Update>(
    "_ZN18controller_manager17ControllerManager6updateERKN6rclcpp4TimeERKNS1_8DurationE");
  current.update_start = now(CLOCK_MONOTONIC);
  const int result = real(self, time, period);
  current.update_end = now(CLOCK_MONOTONIC);
  return result;
}

// void ControllerManager::write(const rclcpp::Time &, const rclcpp::Duration &)
void _ZN18controller_manager17ControllerManager5writeERKN6rclcpp4TimeERKNS1_8DurationE(
  void * self, const void * time, const void * period)
{
  static const auto real = next<Step>(
    "_ZN18controller_manager17ControllerManager5writeERKN6rclcpp4TimeERKNS1_8DurationE");
  current.write_start = now(CLOCK_MONOTONIC);
  real(self, time, period);
  current.write_end = now(CLOCK_MONOTONIC);
  current.cpu_end = now(CLOCK_THREAD_CPUTIME_ID);
  if (header != nullptr) {
    const int64_t index = header->count.load(std::memory_order_relaxed);
    if (index < header->capacity) {
      records[index] = current;
      header->count.store(index + 1, std::memory_order_release);
    }
  }
  // A cycle that starts without sleeping has no known deadline.
  current = Record{};
  current.wake = now(CLOCK_MONOTONIC);
  current.cpu_wake = now(CLOCK_THREAD_CPUTIME_ID);
}

// Versions of ros2_control that use std::this_thread::sleep_until end in one of these two.
int nanosleep(const timespec * request, timespec * remaining)
{
  static const auto real = next<int (*)(const timespec *, timespec *)>("nanosleep");
  const int64_t start = is_control_thread ? now(CLOCK_MONOTONIC) : 0;
  const int result = real(request, remaining);
  after_sleep(
    now(CLOCK_MONOTONIC) - start - (request->tv_sec * 1000000000LL + request->tv_nsec));
  return result;
}

int clock_nanosleep(clockid_t clock, int flags, const timespec * request, timespec * remaining)
{
  static const auto real =
    next<int (*)(clockid_t, int, const timespec *, timespec *)>("clock_nanosleep");
  const int64_t start = is_control_thread ? now(clock) : 0;
  const int result = real(clock, flags, request, remaining);
  const int64_t target = request->tv_sec * 1000000000LL + request->tv_nsec;
  after_sleep(now(clock) - (flags & TIMER_ABSTIME ? target : start + target));
  return result;
}
}  // extern "C"

// Versions that use the clock of the controller manager.
bool rclcpp::Clock::sleep_until(Time until, Context::SharedPtr context)
{
  using Real = bool (*)(Clock *, Time, Context::SharedPtr);
  static const auto real = next<Real>(
    "_ZN6rclcpp5Clock11sleep_untilENS_4TimeESt10shared_ptrINS_7ContextEE");
  const bool result = real(this, until, context);
  if (is_control_thread) {
    after_sleep((this->now() - until).nanoseconds());
  }
  return result;
}
