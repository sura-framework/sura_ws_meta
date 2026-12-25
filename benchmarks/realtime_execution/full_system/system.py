#!/usr/bin/env python3
"""The three computers of the robot on one switch, with the real software. run(configuration, seconds, folder)."""
import json, os, re, signal, subprocess, sys, time
import numpy as np, yaml
import run_experiment as rx, run as net
H = os.path.expanduser("~"); SHM = "/dev/shm/sys"
RECORD = np.dtype([(n, "<i8") for n in ("deadline", "wake", "read_start", "read_end", "update_start", "update_end", "write_start", "write_end", "cpu_wake", "cpu_end")])
DEFAULT = dict(hosts=["pi4", "pi5", "jetson"], domains=(10, 10, 10), unicast=False, ports=False, prio=False,
    jetson="separate", reliable=True, viewer=0, flood="", alpha="today", poll=250, every=1, block_read=False, rate=200,
    usb=1.0, split=False, pi4_fifo=0, pi5_fifo=0, pi5_loop_core="", load={}, cores={"pi4": "0-3", "pi5": "0-3", "jetson": "0-3"}, bridge_nav=False)

def loop(path, t0, t1, rate):
    with open(path, "rb") as f:
        count = np.frombuffer(f.read(32)[24:32], "<i8")[0]; c = np.fromfile(f, RECORD, count)
    c = c[(c["read_start"] >= t0 * 1e9) & (c["read_start"] <= t1 * 1e9)]
    if not len(c): return None
    r = {}
    k_ = c[c["deadline"] > 0]  # A cycle that starts without sleeping, because the one before was late, has no deadline.
    for k, v in dict(wake=k_["wake"] - k_["deadline"], run=c["write_end"] - c["read_start"], read=c["read_end"] - c["read_start"],
            update=c["update_end"] - c["update_start"], write=c["write_end"] - c["write_start"], response=k_["write_end"] - k_["deadline"]).items():
        if not len(v): continue
        r[k] = {q: round(float(np.percentile(v, p)) / 1e3, 1) for q, p in (("p50", 50), ("p99", 99), ("p999", 99.9), ("max", 100))}
    r["miss"] = round(100 * float(np.mean((c["deadline"] == 0) | (c["write_end"] - c["deadline"] > 1e9 / rate))), 3); r["hz"] = round(len(c) / (t1 - t0), 1)
    return r

def stats(v):
    v = np.array(v, float)
    return {"n": len(v), **({q: round(float(np.percentile(v, p)), 3) for q, p in (("p50", 50), ("p95", 95), ("p99", 99), ("max", 100))} if len(v) else {})}

def reactions(steps, times, values):
    """For each step, the time until the first sample that leaves the drift of the 0.25 s before."""
    out = []; times = np.array(times); values = np.array(values)
    for s in steps:
        a, i, b = np.searchsorted(times, [s - 250e6, s, s + 300e6])
        if i - a < 5: continue
        ref = values[i - 1]; limit = 1.5 * np.abs(values[a:i] - ref).max(0) + 1e-6
        hit = np.nonzero((np.abs(values[i:b] - ref) > limit).any(1))[0]
        if len(hit): out.append((times[i + hit[0]] - s) / 1e6)
    return out

def run(cfg, seconds, out):
    c = {**DEFAULT, **cfg}; on = c["hosts"]
    net.sh(f"rm -rf {SHM}; mkdir -p {SHM} {out}; {H}/net/topo.sh up")
    dom = dict(zip(("pi4", "pi5", "jetson"), c["domains"])); dom["gcs"] = dom["jetson"]
    if c["prio"]:  # The existing rules cover domains 10 and 30.
        net.qos()
    mc = "<AllowMulticast>spdp</AllowMulticast>" if c["unicast"] else ""
    disc = "<Discovery><ParticipantIndex>auto</ParticipantIndex><MaxAutoParticipantIndex>100</MaxAutoParticipantIndex></Discovery>" if c["prio"] or c["ports"] else ""
    env0 = dict(os.environ, RMW_IMPLEMENTATION="rmw_cyclonedds_cpp", ROS_LOG_DIR=SHM + "/log",
        CYCLONEDDS_URI=f"<CycloneDDS><Domain><General><Interfaces><NetworkInterface name='eth0'/></Interfaces>{mc}</General>{disc}</Domain></CycloneDDS>")
    env0.pop("LD_PRELOAD", None)
    procs, roots = [], {h: [] for h in ("pi4", "pi5", "jetson")}
    def start(host, cmd, tool=False, env=None, domain=None, **kw):
        e = dict(env0, ROS_DOMAIN_ID=str(dom[host] if domain is None else domain), **(env or {}))
        pre = ["ip", "netns", "exec", host] + ([] if tool else ["taskset", "-c", c["cores"][host]])
        log = open(f"{SHM}/{host}.log", "a")
        p = subprocess.Popen(pre + cmd, env=e, stdout=kw.pop("stdout", log), stderr=log, start_new_session=True, text=True, **kw)
        procs.append(p)
        if not tool: roots[host].append(p.pid)
        return p
    exe = lambda pkg, name: f"{subprocess.run(['ros2','pkg','prefix',pkg],capture_output=True,text=True).stdout.strip()}/lib/{pkg}/{name}"
    def bridge(host, topics):
        y = f"{SHM}/bridge_{host}.yaml"
        yaml.safe_dump({"name": f"bridge_{host}", "topics": {t: {"type": ty, "from_domain": a, "to_domain": b} for t, ty, a, b in topics}}, open(y, "w"))
        return start(host, [exe("domain_bridge", "domain_bridge"), y])
    probe = rx.package_file("libloop_probe.so"); shim = exe("sysbench", "libserialshim.so")
    warm = 25 if "pi4" in on else 14; begin = time.monotonic(); result = {"cfg": c}
    try:
        cycles = str(int((seconds + warm + 40) * 210)); fifo = ["chrt", "-f", "20"]; hard = ["chrt", "-f", "70"]
        wl = None
        if "pi4" in on:
            wl = start("pi4", fifo + [rx.package_file("workload"), "bluerov", SHM + "/wl.json", str(warm), str(seconds), "0"], tool=True, env={"TP_CHAIN": "1"}, stdout=subprocess.PIPE)
            start("pi4", fifo + [exe("sysbench", "harness_pi4"), SHM + "/pi4.txt", "bluerov"], tool=True)
            start("pi4", ["ros2", "launch", "sura_bringup", "sura_bringup.launch.py", "robot_namespace:=bluerov", "--launch-prefix", f"env LD_PRELOAD={probe}", "--launch-prefix-filter", "ros2_control_node$"],
                  env={"SURA_PROBE_FILE": SHM + "/pi4.bin", "SURA_PROBE_CYCLES": cycles})
        h5 = None
        if "pi5" in on:
            urdf = open(H + "/sys/pi5.urdf").read().replace("FREQ", str(c["poll"]))
            split = c["split"]; prefix = "/task_priority"
            tp = yaml.safe_load(open(H + "/pi5/src/task_priority_kinematic_control/config/task_priority_controller_ros2_control.yaml"))
            p = tp["task_priority_controller"]["ros__parameters"]
            p.update(base_command_mode="topic", base_command_topic="/bluerov/controller/body_velocity/setpoint", navigator_topic="/bluerov/navigator/navigation", navigator_timeout=0.5, robot_description=urdf)
            m = tp["controller_manager"]["ros__parameters"]; m.update(update_rate=c["rate"], robot_description=urdf, lock_memory=False)
            m["joint_state_broadcaster"] = {"type": "joint_state_broadcaster/JointStateBroadcaster"}
            m["jaws"] = {"type": "forward_command_controller/ForwardCommandController"}
            tp["jaws"] = {"ros__parameters": {"joints": ["cirtesub/alpha_left/axis_a", "cirtesub/alpha_right/axis_a"], "interface_name": "velocity"}}
            names = ["joint_state_broadcaster", "jaws", "task_priority_controller"]
            if split:  # The arms in ros2_control and Task Priority in its own process, joined by topics.
                node = dict(p, rate_hz=float(c["rate"]), joint_states_topic="/joint_states", base_command_topic="/base_cmd", left_arm_command_topic="/left/commands", right_arm_command_topic="/right/commands")
                yaml.safe_dump({"task_priority_runtime": {"ros__parameters": node}}, open(SHM + "/tp.yaml", "w"))
                del tp["task_priority_controller"], m["task_priority_controller"]
                for s in ("left", "right"):
                    m[s] = {"type": "forward_command_controller/ForwardCommandController"}
                    tp[s] = {"ros__parameters": {"joints": [f"cirtesub/alpha_{s}/axis_{a}" for a in "bcde"], "interface_name": "velocity"}}
                names = ["joint_state_broadcaster", "jaws", "left", "right"]
            yaml.safe_dump(tp, open(SHM + "/pi5.yaml", "w"))
            ae = {"ALPHA_MODE": c["alpha"], "ALPHA_REQ_EVERY": str(c["every"]), "SURA_PROBE_FILE": SHM + "/pi5.bin", "SURA_PROBE_CYCLES": cycles, "LD_PRELOAD": f"{probe}:{shim}"}
            if c["block_read"]: ae["ALPHA_BLOCK_READ"] = "1"
            h5 = start("pi5", hard + [exe("sysbench", "harness_pi5"), SHM + "/pi5.txt", "/joint_states", prefix, str(int(seconds / .47)), str(c["usb"])], tool=True, stdin=subprocess.PIPE,
                       env={} if "pi4" in on else {"FAKE_NAV": "1"})
            time.sleep(1.5)
            start("pi5", [exe("controller_manager", "ros2_control_node"), "--ros-args", "--params-file", SHM + "/pi5.yaml"], env=ae)
            time.sleep(3)
            start("pi5", [exe("controller_manager", "spawner"), *names, "--activate-as-group"], tool=True)
            if split: start("pi5", [exe("task_priority_kinematic_control", "task_priority_runtime"), "--ros-args", "--params-file", SHM + "/tp.yaml"])
        if "jetson" in on:
            start("jetson", ["ros2", "launch", H + "/sys/jetson.launch.py"], env={"OMP_WAIT_POLICY": c.get("omp", "PASSIVE"), "JETSON_MODE": c["jetson"], "JETSON_RELIABLE": str(int(c["reliable"])), "JETSON_HZ": str(c.get("hz", 30)), "JETSON_W": str(c.get("w", 1280)), "JETSON_H": str(c.get("h", 720))})
            image = "/bluerov/down_camera/zed_node/rgb/image_rect_color"
            for i in range(c["viewer"]): start("gcs", [exe("sysbench", "viewer"), f"{SHM}/view{i}.txt", image, "0" if c.get("viewer_be") else "1"], tool=True)
            start("pi4", ["chrt", "-f", "20", exe("sysbench", "viewer"), f"{SHM}/det.txt", "/bluerov/down_camera/aruco_detections", "0", "detections"], tool=True)
            if dom["jetson"] != dom["pi4"]: bridge("jetson", [("/bluerov/down_camera/aruco_detections", "aruco_opencv_msgs/msg/ArucoDetection", dom["jetson"], dom["pi4"])])
        if "pi5" in on and dom["pi5"] != dom["pi4"]:
            bridge("pi5", [("/bluerov/navigator/navigation", "sura_msgs/msg/Navigator", dom["pi4"], dom["pi5"]), ("/bluerov/controller/body_velocity/setpoint", "geometry_msgs/msg/Twist", dom["pi5"], dom["pi4"])])
        if c["flood"]:
            start("pi4", ["iperf3", "-s"], tool=True); time.sleep(.3)
            start("gcs", ["iperf3", "-c", "10.0.0.2", "-u", "-b", c["flood"], "-l", "1400", "-t", "600"], tool=True)
        time.sleep(max(0, warm - 6 - (time.monotonic() - begin)))
        class A: loop_deadline = False
        if c["pi4_fifo"] and "pi4" in on:
            A.chain_fifo = c["pi4_fifo"]; rx.apply_priorities(roots["pi4"][0], A)
        if "pi5" in on:
            for pid in [q for r_ in roots["pi5"] for q in rx.descendants(r_)]:
                for tid in os.listdir(f"/proc/{pid}/task"):
                    rt = os.sched_getscheduler(int(tid)) == os.SCHED_FIFO; name = rx.read_text(f"/proc/{pid}/task/{tid}/comm").strip()
                    if not rt and c["pi5_fifo"]: subprocess.run(["chrt", "-f", "-p", str(c["pi5_fifo"]), tid], check=False)
                    if c["pi5_loop_core"]:
                        loop_, rest = c["pi5_loop_core"].split("/"); os.sched_setaffinity(int(tid), rx.cores(loop_ if rt else rest))
        for h, n in c["load"].items(): start(h, ["taskset", "-c", c.get("load_cores", "0-3"), "stress-ng", "--cpu", str(n - 1), "--stream", "1", "--quiet"], tool=True) if n > 1 else None
        if wl:
            line = wl.stdout.readline(); assert line.startswith("STEADY_START"), line
        else: time.sleep(max(0, warm - (time.monotonic() - begin)))
        snap = lambda: {h: [rx.snapshot(p) for p in v] for h, v in roots.items()}
        port = lambda: {h: (int(open(f"/sys/class/net/sw-{h}/statistics/tx_bytes").read()), int(open(f"/sys/class/net/sw-{h}/statistics/tx_packets").read())) for h in ("pi4", "pi5", "jetson", "gcs")}
        a, pa, t0, r0 = snap(), port(), time.monotonic(), time.time_ns()
        if h5: h5.stdin.write("\n"); h5.stdin.flush()
        if c.get("cut"):  # Pull the cable of the Pi 5 in the middle.
            time.sleep(seconds / 2); subprocess.run("ip netns exec pi5 ip link set eth0 down", shell=True); result["cut_ns"] = time.time_ns(); time.sleep(seconds / 2 - 1)
        else: time.sleep(seconds - 1)
        b, pb, t1, r1 = snap(), port(), time.monotonic(), time.time_ns(); time.sleep(1)
        result["alive"] = {h: [subprocess.run(["kill", "-0", str(p)], capture_output=True).returncode == 0 for p in v] for h, v in roots.items()}
    finally:
        for p in reversed(procs):
            try: os.killpg(p.pid, signal.SIGINT)
            except ProcessLookupError: pass
        time.sleep(2.5)
        for p in procs:
            try: os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        subprocess.run("pkill -9 stress-ng; pkill -9 iperf3", shell=True)
    dt = t1 - t0
    result["mbit"] = {h: round((pb[h][0] - pa[h][0]) * 8e-6 / dt, 1) for h in pa}; result["pps"] = {h: round((pb[h][1] - pa[h][1]) / dt) for h in pa}
    result["host"] = {}
    for h in on:
        cpu = wait = pss = n = th = 0; names = {}
        for x, y in zip(a[h], b[h]):
            for pid, q in y["processes"].items():
                old = x["processes"].get(pid, {"threads": {}})["threads"]; mine = 0
                for tid, t in q["threads"].items():
                    o = old.get(tid, {}); mine += t["cpu_ns"] - o.get("cpu_ns", 0); wait += t["wait_ns"] - o.get("wait_ns", 0); th += 1
                if re.fullmatch("ros2|ip|taskset", q["name"]): continue  # The launcher.
                n += 1; pss += q["pss_kib"] / 1024; cpu += mine; names[q["name"]] = [round(mine / dt / 1e7, 1), round(q["pss_kib"] / 1024, 1)]
        result["host"][h] = {"cpu": round(cpu / dt / 1e7, 1), "wait_ms_s": round(wait / dt / 1e6, 1), "pss": round(pss, 1), "processes": n, "threads": th, "each": names}
    for h in ("pi4", "pi5"):
        if h in on: result["loop_" + h] = loop(f"{SHM}/{h}.bin", t0, t1, 200 if h == "pi4" else c["rate"])
    read = lambda n: [l.split() for l in open(f"{SHM}/{n}.txt", errors="ignore")] if os.path.exists(f"{SHM}/{n}.txt") else []
    p5, p4 = read("pi5"), read("pi4"); good = lambda l: len(l) > 1 and r0 < int(l[1]) < r1
    steps = [int(l[1]) for l in p5 if l[0] == "step" and good(l)]
    if "pi5" in on:
        origin = int(p5[0][1]); js = [(int(l[2]), float(l[3])) for l in p5 if l[0] == "js" and good(l) and len(l) > 3 and l[3] != "nan"]
        stamp = np.array([x[0] for x in js], float); phase = (np.array([x[1] for x in js]) - 1.6) / 0.04 * 8.0
        age = (((stamp - origin) / 1e9) - phase) % 8.0; result["arm_state_age_ms"] = stats(age[age < 4] * 1e3)
        for side in (0, 1):
            arms = {}
            for l in p5:
                if l[0] == "arm" and good(l) and int(l[2]) == side: arms.setdefault(int(l[1]), {})[int(l[3])] = float(l[4])
            last, T, V = {}, [], []
            for t in sorted(arms): last.update(arms[t]); T.append(t); V.append([last.get(j, 0) for j in range(1, 5)])
            if side == 0 and T: result["step_to_arm_ms"] = stats(reactions(steps, T, V))
            result.setdefault("arm_commands_hz", []).append(round(sum(4 in a for a in arms.values()) / dt, 1))
        nav = np.array([int(l[1]) for l in p5 if l[0] == "nav" and good(l)]); result["nav_gap_ms"] = stats(np.diff(nav) / 1e6)
    if "pi4" in on:
        for k, n in (("cmd", "step_to_command_ms"), ("thr", "step_to_thrusters_ms")):
            rows = [l for l in p4 if l[0] == k and good(l) and len(l) == (8 if k == "cmd" else 10)]
            if rows and steps: result[n] = stats(reactions(steps, [int(l[1]) for l in rows], [[float(x) for x in l[2:]] for l in rows]))
            if k == "cmd" and rows: result["command_gap_ms"] = stats(np.diff([int(l[1]) for l in rows]) / 1e6)
        pose = [l for l in p4 if l[0] == "pose" and good(l)]; result["image_to_pose_ms"] = stats([(int(l[1]) - int(l[2])) / 1e6 for l in pose]); result["pose_hz"] = round(len(pose) / dt, 1)
    if "jetson" in on:
        d = [l for l in read("det") if good(l)]; result["detections_hz"] = round(len(d) / dt, 1); result["image_to_detection_ms"] = stats([(int(l[1]) - int(l[2])) / 1e6 for l in d])
    if c["viewer"]:
        v = [l for l in read("view0") if good(l)]; result["viewer_hz"] = round(len(v) / dt, 1); result["viewer_ms"] = stats([(int(l[1]) - int(l[2])) / 1e6 for l in v])
    if c.get("cut"): subprocess.run(["cp", f"{SHM}/pi4.txt", out])
    result["steps"] = len(steps)
    json.dump(result, open(out + "/result.json", "w")); subprocess.run(f"cp {SHM}/*.log {out}/", shell=True)
    return result

if __name__ == "__main__":
    r = run(json.loads(sys.argv[1]), float(sys.argv[2]), sys.argv[3]); r.pop("cfg"); print(json.dumps(r, indent=1))
