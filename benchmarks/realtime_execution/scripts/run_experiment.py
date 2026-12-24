#!/usr/bin/env python3
"""Run one experiment on one version of SURA and save everything that was measured.

It starts SURA, waits, measures and stops SURA. See README.md. It only uses the standard library,
and needs the workspace of the version to be sourced.
"""

import argparse
import datetime
import json
import os
import platform
import re
import signal
import subprocess
import sys
import threading
import time

TICKS = os.sysconf("SC_CLK_TCK")


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read()
    except OSError:
        return ""


def command_output(*command):
    try:
        return subprocess.run(
            command, capture_output=True, text=True, timeout=20, check=False
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


# --- Metadata ---------------------------------------------------------------------------


def repositories(workspace):
    """Commit and local changes of every repository of the workspace."""
    found = {}
    source = os.path.join(workspace, "src")
    for root, folders, files in os.walk(source, followlinks=True):
        if ".git" in folders or ".git" in files:
            changes = command_output("git", "-C", root, "status", "--porcelain")
            found[os.path.relpath(root, source)] = {
                "commit": command_output("git", "-C", root, "rev-parse", "HEAD"),
                "modified": [line[3:] for line in changes.splitlines()],
            }
            folders.clear()
    return found


def build_types(workspace):
    found = {}
    build = os.path.join(workspace, "build")
    for package in sorted(os.listdir(build)) if os.path.isdir(build) else []:
        cache = read_text(os.path.join(build, package, "CMakeCache.txt"))
        values = dict(re.findall(r"^(CMAKE_BUILD_TYPE|CMAKE_CXX_FLAGS):\w+=(.*)$", cache, re.M))
        if values:
            found[package] = values
    return found


def governors():
    base = "/sys/devices/system/cpu"
    return {
        cpu: read_text(f"{base}/{cpu}/cpufreq/scaling_governor").strip()
        for cpu in sorted(os.listdir(base))
        if re.fullmatch(r"cpu\d+", cpu)
    }


def metadata(arguments):
    os_release = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', read_text("/etc/os-release"), re.M))
    cpu = re.search(r"^model name\s*:\s*(.*)$", read_text("/proc/cpuinfo"), re.M)
    return {
        "started": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "arguments": {key: value for key, value in vars(arguments).items()},
        "platform": arguments.platform,
        "board": read_text("/proc/device-tree/model").strip("\0\n") or (cpu and cpu[1]),
        "architecture": platform.machine(),
        "cores": os.cpu_count(),
        "memory_total_kib": int(re.search(r"MemTotal:\s*(\d+)", read_text("/proc/meminfo"))[1]),
        "operating_system": os_release.get("PRETTY_NAME"),
        "kernel": platform.release() + " " + platform.version(),
        "kernel_command_line": read_text("/proc/cmdline").strip(),
        "cpu_governors": governors(),
        "ros_distribution": os.environ.get("ROS_DISTRO"),
        "rmw": os.environ.get("RMW_IMPLEMENTATION", "default"),
        "dds_configuration": {
            name: os.environ[name]
            for name in ("CYCLONEDDS_URI", "FASTRTPS_DEFAULT_PROFILES_FILE", "ROS_DOMAIN_ID",
                         "ROS_LOCALHOST_ONLY")
            if name in os.environ
        },
        "compiler": command_output(os.environ.get("CXX", "c++"), "--version").split("\n")[0],
        "build_types": build_types(arguments.workspace),
        "repositories": repositories(arguments.workspace),
    }


# --- Computer ---------------------------------------------------------------------------


def descendants(root):
    children = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        stat = read_text(f"/proc/{pid}/stat")
        if stat:
            children.setdefault(int(stat.rsplit(")", 1)[1].split()[1]), []).append(int(pid))
    found, pending = [], [root]
    while pending:
        pid = pending.pop()
        found.append(pid)
        pending.extend(children.get(pid, []))
    return found


def process_name(pid):
    command = read_text(f"/proc/{pid}/cmdline").split("\0")
    name = os.path.basename(command[0])
    if name.startswith("python") and len(command) > 1:
        name = os.path.basename(command[1])
    for argument in command:
        if argument.startswith("__node:="):
            name = argument[len("__node:="):]
    return name


def status_value(text, key):
    match = re.search(rf"^{key}:\s*(\d+)", text, re.M)
    return int(match[1]) if match else 0


def snapshot(root):
    """Counters of every thread and memory of every process of SURA."""
    processes = {}
    for pid in descendants(root):
        rollup = read_text(f"/proc/{pid}/smaps_rollup")
        threads = {}
        for tid in os.listdir(f"/proc/{pid}/task") if os.path.isdir(f"/proc/{pid}/task") else []:
            base = f"/proc/{pid}/task/{tid}"
            stat = read_text(f"{base}/stat")
            schedule = read_text(f"{base}/schedstat").split()
            if not stat or len(schedule) < 3:
                continue
            fields = stat.rsplit(")", 1)[1].split()
            status = read_text(f"{base}/status")
            migrations = re.search(r"nr_migrations\s*:\s*(\d+)", read_text(f"{base}/sched"))
            threads[tid] = {
                "name": read_text(f"{base}/comm").strip(),
                "cpu_ns": int(schedule[0]),
                "wait_ns": int(schedule[1]),  # Ready to run, but waiting for a core.
                "switches": status_value(status, "voluntary_ctxt_switches"),
                "preemptions": status_value(status, "nonvoluntary_ctxt_switches"),
                "minor_faults": int(fields[7]),
                "major_faults": int(fields[9]),
                "migrations": int(migrations[1]) if migrations else None,
                "policy": int(fields[38]),  # 0 normal, 1 FIFO, 2 round robin
                "priority": int(fields[37]),
                "cores_allowed": (re.search(r"Cpus_allowed_list:\s*(\S+)", status) or [None, None])[1],
            }
        if threads:
            processes[str(pid)] = {
                "name": process_name(pid),
                "pss_kib": status_value(rollup, "Pss_Anon") + status_value(rollup, "Pss_File"),
                "rss_kib": status_value(read_text(f"/proc/{pid}/status"), "VmRSS"),
                "threads": threads,
            }
    return {"time": time.monotonic(), "processes": processes}


class Monitor(threading.Thread):
    """One sample per second of the whole computer."""

    def __init__(self):
        super().__init__(daemon=True)
        self.samples = []
        self.stopped = threading.Event()
        self.start()

    def run(self):
        while True:
            cores = {
                line.split()[0]: [int(value) for value in line.split()[1:9]]
                for line in read_text("/proc/stat").splitlines()
                if line.startswith("cpu")
            }
            frequencies = [
                read_text(f"/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_cur_freq").strip()
                for i in range(os.cpu_count())
            ]
            temperature = read_text("/sys/class/thermal/thermal_zone0/temp").strip()
            self.samples.append({
                "time": time.monotonic(),
                "cpu_ticks": cores,
                "frequency_khz": [int(value) for value in frequencies if value],
                "temperature_c": int(temperature) / 1000 if temperature else None,
                # Raspberry Pi: 0 unless there was low voltage or throttling.
                "throttled": read_text("/sys/devices/platform/soc/soc:firmware/get_throttled").strip(),
                "memory_available_kib": status_value(read_text("/proc/meminfo"), "MemAvailable"),
            })
            if self.stopped.wait(1.0):
                return


# --- CPU partitioning and load -----------------------------------------------------------


def cores(text):
    found = set()
    for part in text.split(","):
        first, _, last = part.partition("-")
        found.update(range(int(first), int(last or first) + 1))
    return found


def apply_partition(root, partition):
    """Assign every thread of SURA to the cores of its group. It ends with the processes."""
    for pid in descendants(root):
        name = process_name(pid)
        allowed = next((value for pattern, value in partition["processes"].items()
                        if re.fullmatch(pattern, name)), partition["others"])
        for tid in os.listdir(f"/proc/{pid}/task") if os.path.isdir(f"/proc/{pid}/task") else []:
            try:
                control = name == "ros2_control_node" and os.sched_getscheduler(int(tid)) == os.SCHED_FIFO
                os.sched_setaffinity(int(tid), cores(partition["control_thread"] if control else allowed))
            except ProcessLookupError:
                continue


CHAIN = r"controller_arbitrator|ekf_filter_node|localization_container|ros2_control_node"


def apply_priorities(root, arguments):
    """Real-time priority for the nodes between the sensors, the commands and the control loop."""
    changed = []
    for pid in descendants(root):
        name = process_name(pid)
        for tid in os.listdir(f"/proc/{pid}/task") if os.path.isdir(f"/proc/{pid}/task") else []:
            loop = name == "ros2_control_node" and os.sched_getscheduler(int(tid)) == os.SCHED_FIFO
            if loop and arguments.loop_deadline:
                command = ["chrt", "-d", "--sched-runtime", "1000000", "--sched-deadline", "2000000",
                           "--sched-period", "5000000", "-p", "0", tid]
            elif not loop and arguments.chain_fifo and re.fullmatch(CHAIN, name):
                command = ["chrt", "-f", "-p", str(arguments.chain_fifo), tid]
            else:
                continue
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            changed.append([name, tid, result.returncode, result.stderr.strip()])
    return changed


def start_load(arguments, partition):
    """Other programs competing for the computer: arithmetic workers and one of memory."""
    if not arguments.load:
        return None
    command = [arguments.stress, "--cpu", str(arguments.load - 1), "--stream", "1", "--quiet"]
    allowed = arguments.load_cores.replace(" ", ",") or (partition and partition["load"])
    if allowed:
        command = ["taskset", "-c", allowed, *command]
    return subprocess.Popen(command, start_new_session=True)


def keep_awake(core):
    """Occupy a core only when nobody else wants it, so that it never sleeps. Only to diagnose."""
    if core is None:
        return None
    return subprocess.Popen(
        ["chrt", "-i", "0", "taskset", "-c", str(core), sys.executable, "-c", "while True: pass"],
        start_new_session=True)


# --- Experiment -------------------------------------------------------------------------


def stop(process):
    if process is None or process.poll() is not None:
        return
    for number, seconds in ((signal.SIGINT, 15), (signal.SIGTERM, 5), (signal.SIGKILL, 5)):
        try:
            os.killpg(process.pid, number)
            process.wait(seconds)
            return
        except (subprocess.TimeoutExpired, ProcessLookupError):
            continue


def package_file(name):
    for prefix in os.environ.get("AMENT_PREFIX_PATH", "").split(":"):
        path = os.path.join(prefix, "lib", "sura_benchmark", name)
        if os.path.exists(path):
            return path
    sys.exit(f"{name} not found: build sura_benchmark and source the workspace.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="name of the version, for example V0")
    parser.add_argument("workspace", type=os.path.abspath, help="folder with src, build, install")
    parser.add_argument("results", type=os.path.abspath, help="folder for the results")
    parser.add_argument("--robot", default="bluerov")
    parser.add_argument("--platform", default="unknown", help="for example cloud, pi4, robot")
    parser.add_argument("--repetition", type=int, default=1)
    parser.add_argument("--warm-up", type=float, default=45.0,
                        help="seconds from the start of SURA to the measurement")
    parser.add_argument("--duration", type=float, default=600.0, help="seconds of measurement")
    parser.add_argument("--trials", type=int, default=100, help="latency trials of each kind")
    parser.add_argument("--rate", type=int, default=200, help="control rate, to size the probe")
    parser.add_argument("--no-probe", action="store_true", help="to measure the cost of the probe")
    parser.add_argument("--real", action="store_true",
                        help="real robot: no simulated sensors, no activation, no latency trials")
    parser.add_argument("--partition", help="JSON file of configs/cpu_partitioning")
    parser.add_argument("--load", type=int, default=0,
                        help="workers of stress-ng: all but one use the CPU and the last the memory")
    parser.add_argument("--load-cores", default="",
                        help="cores of the load, for example \"0 3\" (default: any)")
    parser.add_argument("--keep-awake", type=int, metavar="CORE",
                        help="core that must not sleep, to see the cost of waking it up")
    parser.add_argument("--chain-fifo", type=int, default=0,
                        help="SCHED_FIFO priority of the arbitrator, the localization and the "
                             "communication threads of ros2_control_node")
    parser.add_argument("--loop-deadline", action="store_true",
                        help="SCHED_DEADLINE for the control loop, instead of SCHED_FIFO")
    parser.add_argument("--stress", default="stress-ng", help="path of stress-ng")
    arguments = parser.parse_args()
    partition = json.loads(read_text(arguments.partition)) if arguments.partition else None

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    identifier = f"{stamp}_{arguments.platform}_{arguments.version}_r{arguments.repetition}"
    folder = os.path.join(arguments.results, identifier)
    os.makedirs(folder)
    details = metadata(arguments)
    details["identifier"] = identifier
    details["partition"] = partition

    memory_file = f"/dev/shm/{identifier}.bin"
    environment = dict(os.environ)
    seconds = arguments.warm_up + arguments.duration + 3 * arguments.trials + 60
    environment["SURA_PROBE_FILE"] = memory_file
    environment["SURA_PROBE_CYCLES"] = str(int(seconds * arguments.rate))
    launch = ["ros2", "launch", "sura_bringup", "sura_bringup.launch.py",
              f"robot_namespace:={arguments.robot}"]
    if not arguments.no_probe:
        launch += ["--launch-prefix", f"env LD_PRELOAD={package_file('libloop_probe.so')}{os.environ.get('EXTRA_PRELOAD', '')}",
                   "--launch-prefix-filter", "ros2_control_node$"]

    sura = workload = load = awake = None
    with open(os.path.join(folder, "sura.log"), "w", encoding="utf-8") as log:
        try:
            monitor = Monitor()
            launched = time.monotonic()
            if not arguments.real:
                # It stands for the hardware of the robot, which does not compete for the cores.
                priority = ["chrt", "-f", "20"]
                workload = subprocess.Popen(
                    [*priority, package_file("workload"), arguments.robot,
                     os.path.join(folder, "workload.json"), str(arguments.warm_up),
                     str(arguments.duration), str(arguments.trials)],
                    stdout=subprocess.PIPE, stderr=log, text=True, start_new_session=True,
                )
            sura = subprocess.Popen(
                launch, stdout=log, stderr=log, env=environment, start_new_session=True
            )
            time.sleep(max(0.0, arguments.warm_up - 8.0))
            if partition:
                apply_partition(sura.pid, partition)
            details["priorities_changed"] = apply_priorities(sura.pid, arguments)
            load = start_load(arguments, partition)
            awake = keep_awake(arguments.keep_awake)
            if workload is None:
                time.sleep(8.0)
                before = snapshot(sura.pid)
                time.sleep(arguments.duration)
                after = snapshot(sura.pid)
            else:
                before = after = None
                for line in workload.stdout:
                    if line.startswith("STEADY_START"):
                        before = snapshot(sura.pid)
                    elif line.startswith("STEADY_END"):
                        after = snapshot(sura.pid)
                workload.wait(30)
            if before is None or after is None:
                sys.exit(f"The experiment failed. See {folder}/sura.log")
            details["launched"] = launched
            # A node that fell makes the version look cheaper than it is.
            details["died"] = re.findall(
                r"^\[ERROR\] \[(.+?)\]: process has died", read_text(log.name), re.M)
            details["valid"] = sura.poll() is None and not details["died"]
        finally:
            stop(load)
            stop(awake)
            stop(workload)
            stop(sura)
            monitor.stopped.set()
            monitor.join()
            if os.path.exists(memory_file):
                subprocess.run(["cp", "--sparse=always", memory_file,
                                os.path.join(folder, "loop.bin")], check=False)
                os.remove(memory_file)

    for name, value in (("metadata", details), ("before", before), ("after", after),
                        ("computer", monitor.samples)):
        with open(os.path.join(folder, f"{name}.json"), "w", encoding="utf-8") as file:
            json.dump(value, file, indent=1 if name == "metadata" else None)
    print(folder, "" if details["valid"] else f"NOT VALID, died: {details['died']}")


if __name__ == "__main__":
    main()
