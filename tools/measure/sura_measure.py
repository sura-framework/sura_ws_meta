#!/usr/bin/env python3
"""Measure SURA on the robot computer, to compare two versions. See README.md."""

import argparse
import json
import os
import sys
import threading
import time

TICKS_PER_SECOND = os.sysconf("SC_CLK_TCK")
PAGE_MIB = os.sysconf("SC_PAGE_SIZE") / 2**20


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def summary(values):
    if not values:
        return {"count": 0}
    return {
        "count": len(values),
        "p50": round(percentile(values, 0.50), 3),
        "p95": round(percentile(values, 0.95), 3),
        "p99": round(percentile(values, 0.99), 3),
        "max": round(max(values), 3),
    }


# --- Computer ---------------------------------------------------------------------------


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read()
    except OSError:
        return ""


def cpu_times():
    values = [int(value) for value in read_text("/proc/stat").split("\n", 1)[0].split()[1:9]]
    idle = values[3] + values[4]
    return sum(values), idle


def available_memory_mib():
    for line in read_text("/proc/meminfo").splitlines():
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) / 1024
    return 0.0


def temperature_c():
    text = read_text("/sys/class/thermal/thermal_zone0/temp").strip()
    return int(text) / 1000 if text else None


def cpu_frequency_mhz():
    text = read_text("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq").strip()
    return int(text) / 1000 if text else None


def ros_processes():
    """Return {pid: (name, cpu seconds, memory MiB)} of the ROS processes."""
    processes = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        if int(pid) == os.getpid():
            continue
        command = read_text(f"/proc/{pid}/cmdline").split("\0")
        if "--ros-args" not in command and "launch" not in command[:4]:
            continue
        stat = read_text(f"/proc/{pid}/stat")
        if not stat:
            continue
        fields = stat.rsplit(")", 1)[1].split()
        name = os.path.basename(command[0])
        if name.startswith("python"):
            name = os.path.basename(command[1])
        for argument in command:
            if argument.startswith("__node:="):
                name = argument[len("__node:="):]
        cpu = (int(fields[11]) + int(fields[12])) / TICKS_PER_SECOND
        processes[pid] = (name, cpu, int(fields[21]) * PAGE_MIB)
    return processes


class ComputerMonitor:
    """Sample the CPU of the whole computer until stop() is called."""

    def __init__(self, period=0.5):
        self.period = period
        self.cpu = []
        self.temperature = []
        self.frequency = []
        self.memory = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        previous = cpu_times()
        while not self._stop.wait(self.period):
            current = cpu_times()
            total, idle = current[0] - previous[0], current[1] - previous[1]
            previous = current
            self.cpu.append(100.0 * (total - idle) / max(total, 1))
            self.memory.append(available_memory_mib())
            for values, value in (
                (self.temperature, temperature_c()),
                (self.frequency, cpu_frequency_mhz()),
            ):
                if value is not None:
                    values.append(value)

    def stop(self):
        self._stop.set()
        self._thread.join()
        result = {
            "cpu_percent": summary(self.cpu),
            "seconds_over_90_percent": sum(self.period for cpu in self.cpu if cpu > 90.0),
            "memory_available_min_mib": round(min(self.memory, default=0.0), 1),
        }
        if self.temperature:
            result["temperature_max_c"] = max(self.temperature)
        if self.frequency:
            result["frequency_min_mhz"] = min(self.frequency)
        return result


# --- ROS --------------------------------------------------------------------------------


class Robot:
    def __init__(self, namespace):
        import rclpy

        self.rclpy = rclpy
        rclpy.init()
        self.node = rclpy.create_node("sura_measure")
        self.namespace = namespace.strip("/")
        self.manager = f"/{self.namespace}/controller/controller_manager"
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self):
        try:
            self.rclpy.spin(self.node)
        except Exception:  # The context is closed at the end of the program.
            pass

    def controllers(self, timeout=2.0):
        from controller_manager_msgs.srv import ListControllers

        client = getattr(self, "_list_client", None)
        if client is None:
            client = self.node.create_client(ListControllers, f"{self.manager}/list_controllers")
            self._list_client = client
        if not client.service_is_ready():
            return {}
        future = client.call_async(ListControllers.Request())
        end = time.monotonic() + timeout
        while not future.done() and time.monotonic() < end:
            time.sleep(0.01)
        if not future.done():
            return {}
        return {item.name: item.state for item in future.result().controller}


def measure_startup(arguments):
    robot = Robot(arguments.robot)
    print("Start SURA now. The measurement ends by itself.")
    while not any(name for name in ros_processes()):
        time.sleep(0.05)
    start = time.monotonic()
    monitor = ComputerMonitor()
    states, last_change = {}, start
    while time.monotonic() - start < arguments.timeout:
        current = robot.controllers()
        if current != states:
            states, last_change = current, time.monotonic()
        if states and time.monotonic() - last_change > arguments.settle:
            break
        time.sleep(0.2)
    result = monitor.stop()
    result["controllers_ready_s"] = round(last_change - start, 1) if states else None
    result["controllers"] = states
    return result


def measure_run(arguments):
    from rclpy.qos import qos_profile_sensor_data
    from rosidl_runtime_py.utilities import get_message

    robot = Robot(arguments.robot)
    time.sleep(3.0)
    prefix = f"/{robot.namespace}/"
    names = [
        "navigator/navigation",
        "sensors/imu",
        "sensors/pressure",
        "sensors/dvl/twist",
        "sensors/gps",
        "controller/thruster_state",
        "controller/thruster_setpoints_sim",
        *arguments.topic,
    ]
    types = dict(robot.node.get_topic_names_and_types())
    arrivals, subscriptions = {}, []
    for name in names:
        topic = name if name.startswith("/") else prefix + name
        if topic not in types or not robot.node.count_publishers(topic):
            continue
        arrivals[topic] = []
        subscriptions.append(
            robot.node.create_subscription(
                get_message(types[topic][0]),
                topic,
                lambda _, times=arrivals[topic]: times.append(time.monotonic()),
                qos_profile_sensor_data,
                raw=True,
            )
        )

    print(f"Measuring for {arguments.duration:.0f} s.")
    before, start = ros_processes(), time.monotonic()
    monitor = ComputerMonitor()
    time.sleep(arguments.duration)
    result = monitor.stop()
    elapsed, after = time.monotonic() - start, ros_processes()

    processes = {}
    for pid, (name, cpu, memory) in after.items():
        if pid in before:
            used = 100.0 * (cpu - before[pid][1]) / elapsed
            previous = processes.get(name, (0.0, 0.0))
            processes[name] = (previous[0] + used, previous[1] + memory)
    result["ros_cpu_percent_of_one_core"] = round(sum(item[0] for item in processes.values()), 1)
    result["processes"] = {
        name: {"cpu_percent": round(cpu, 1), "memory_mib": round(memory, 1)}
        for name, (cpu, memory) in sorted(processes.items(), key=lambda item: -item[1][0])
    }
    result["topics"] = {}
    for topic, times in arrivals.items():
        periods = [1000.0 * (b - a) for a, b in zip(times, times[1:])]
        result["topics"][topic] = {
            "rate_hz": round(len(times) / elapsed, 1),
            "period_ms": summary(periods),
        }
    return result


def measure_latency(arguments):
    from geometry_msgs.msg import Twist
    from std_msgs.msg import Float64MultiArray

    if not arguments.thrusters_can_move:
        sys.exit("This test moves the thrusters. Read README.md and add --thrusters-can-move.")

    robot = Robot(arguments.robot)
    base = f"/{robot.namespace}/controller/"
    output, lock = [], threading.Lock()

    def on_output(message):
        with lock:
            output.append((time.monotonic(), list(message.data)))

    subscription = robot.node.create_subscription(  # noqa: F841
        Float64MultiArray, base + arguments.output_topic, on_output, 50
    )
    publisher = robot.node.create_publisher(Twist, base + "body_velocity/setpoint", 10)
    time.sleep(2.0)
    states = robot.controllers()
    inactive = [n for n in ("body_velocity", "body_force") if states.get(n) != "active"]
    if inactive:
        sys.exit(f"Activate the velocity mode first. Not active: {', '.join(inactive)}.")

    def last_values(count):
        with lock:
            return [data for _, data in output[-count:]]

    latencies, missed = [], 0
    command = Twist()
    try:
        for trial in range(arguments.trials):
            time.sleep(0.5 + 0.007 * (trial % 13))
            recent = last_values(20)
            if len(recent) < 2:
                sys.exit(f"Nothing is received in {base + arguments.output_topic}.")
            noise = max(
                abs(x - y) for a, b in zip(recent, recent[1:]) for x, y in zip(a, b)
            )
            command.linear.x = arguments.velocity if trial % 2 == 0 else -arguments.velocity
            reference = recent[-1]
            with lock:
                output.clear()
            sent = time.monotonic()
            publisher.publish(command)
            time.sleep(0.4)
            with lock:
                changes = [
                    when
                    for when, data in output
                    if max(abs(x - y) for x, y in zip(data, reference)) > 4.0 * noise + 1e-4
                ]
            if changes:
                latencies.append(1000.0 * (changes[0] - sent))
            else:
                missed += 1
    finally:
        publisher.publish(Twist())
        time.sleep(0.2)
    return {"command_to_thrusters_ms": summary(latencies), "missed": missed}


# --- Results ----------------------------------------------------------------------------


def flatten(data, prefix=""):
    for key, value in data.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from flatten(value, name + " > ")
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            yield name, value


def compare(arguments):
    with open(arguments.before, encoding="utf-8") as file:
        before = dict(flatten(json.load(file)))
    with open(arguments.after, encoding="utf-8") as file:
        after = dict(flatten(json.load(file)))
    print(f"{'':70} {'before':>10} {'after':>10} {'change':>8}")
    for name in [*before, *(name for name in after if name not in before)]:
        old, new = before.get(name), after.get(name)
        change = f"{100.0 * (new - old) / old:+.0f} %" if old and new is not None else ""
        cells = ["-" if value is None else f"{value:.1f}" for value in (old, new)]
        print(f"{name[-70:]:70} {cells[0]:>10} {cells[1]:>10} {change:>8}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, function, text in (
        ("startup", measure_startup, "CPU and time until the controllers are ready"),
        ("run", measure_run, "CPU, memory and topic rates while SURA runs"),
        ("latency", measure_latency, "time from a velocity command to the thrusters"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("robot", help="robot namespace, for example bluerov")
        command.add_argument("--save", metavar="FILE", help="write the result to a JSON file")
        command.set_defaults(function=function)
        if name == "startup":
            command.add_argument("--timeout", type=float, default=180.0)
            command.add_argument("--settle", type=float, default=10.0,
                                 help="seconds without changes to consider it finished")
        elif name == "run":
            command.add_argument("--duration", type=float, default=60.0)
            command.add_argument("--topic", action="append", default=[],
                                 help="another topic to measure; it can be repeated")
        else:
            command.add_argument("--trials", type=int, default=40)
            command.add_argument("--velocity", type=float, default=0.1, help="m/s")
            command.add_argument("--output-topic", default="body_force/output")
            command.add_argument("--thrusters-can-move", action="store_true")
    command = commands.add_parser("compare", help="compare two saved results")
    command.add_argument("before")
    command.add_argument("after")

    arguments = parser.parse_args()
    if arguments.command == "compare":
        compare(arguments)
        return
    result = arguments.function(arguments)
    text = json.dumps(result, indent=2)
    print(text)
    if arguments.save:
        with open(arguments.save, "w", encoding="utf-8") as file:
            file.write(text + "\n")
    sys.stdout.flush()
    os._exit(0)  # Do not wait for the ROS thread.


if __name__ == "__main__":
    main()
