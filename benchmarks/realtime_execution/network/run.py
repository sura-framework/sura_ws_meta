#!/usr/bin/env python3
"""One run of the distributed traffic. Prints one JSON line. See SCENARIOS in matrix.py."""
import json, os, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
BIN = HERE + "/install/netbench/lib/netbench/netbench"

def sh(c): subprocess.run(c, shell=True, check=True)

def qos():
    """Control traffic marked by its UDP ports (domains 10 and 30) and sent first by hosts and switch."""
    for n in ("jetson", "pi4", "pi5", "gcs"):
        for first in (7400 + 250 * 10, 7400 + 250 * 30):
            sh(f"ip netns exec {n} iptables -t mangle -A OUTPUT -p udp --dport {first}:{first+249} -j DSCP --set-dscp-class EF")
        for pre, dev in ((f"tc -n {n}", "eth0"), ("tc", f"sw-{n}")):
            sh(f"{pre} qdisc replace dev {dev} root handle 1: htb default 20")
            sh(f"{pre} class add dev {dev} parent 1: classid 1:1 htb rate 400mbit burst 16k quantum 9000")
            sh(f"{pre} class add dev {dev} parent 1:1 classid 1:10 htb rate 100mbit ceil 400mbit prio 0 burst 16k quantum 9000")
            sh(f"{pre} class add dev {dev} parent 1:1 classid 1:20 htb rate 300mbit ceil 400mbit prio 1 burst 16k quantum 9000")
            sh(f"{pre} qdisc add dev {dev} parent 1:10 bfifo limit 64k")
            sh(f"{pre} qdisc add dev {dev} parent 1:20 bfifo limit {'208k' if dev!='eth0' else '1500k'}")
            sh(f"{pre} filter add dev {dev} parent 1: protocol ip u32 match ip tos 0xb8 0xfc flowid 1:10")

def rx(n): return int(open(f"/sys/class/net/sw-{n}/statistics/tx_bytes").read())

def run(s, seconds, tag):
    sh(f"{HERE}/topo.sh up {s.get('snooping', 0)}")
    if s.get("qos"): qos()
    tmp = f"/dev/shm/{tag}"; os.makedirs(tmp, exist_ok=True)
    rmw = s.get("rmw", "cyclonedds")
    base = dict(os.environ, RMW_IMPLEMENTATION={"cyclonedds": "rmw_cyclonedds_cpp", "fastdds": "rmw_fastrtps_cpp", "zenoh": "rmw_zenoh_cpp"}[rmw])
    mc = "<AllowMulticast>spdp</AllowMulticast>" if s.get("multicast") == "spdp" else ""
    # By default CycloneDDS receives on random ports, which cannot be told apart. With this it uses those of its domain.
    disc = "<Discovery><ParticipantIndex>auto</ParticipantIndex><MaxAutoParticipantIndex>100</MaxAutoParticipantIndex></Discovery>" if s.get("qos") else ""
    base["CYCLONEDDS_URI"] = f"<CycloneDDS><Domain><General><Interfaces><NetworkInterface name='eth0'/></Interfaces>{mc}</General>{disc}</Domain></CycloneDDS>"
    procs, d = [], s.get("domains", 1)
    dom = {"jetson": 20 if d > 1 else 10, "gcs": 20 if d > 1 else 10, "pi4": 10, "pi5": 30 if d > 2 else 10}
    def start(n, args, domain=None, rt=True, out=subprocess.DEVNULL):
        env = dict(base, ROS_DOMAIN_ID=str(dom[n] if domain is None else domain))
        if rmw == "zenoh": env["ZENOH_ROUTER_CHECK_ATTEMPTS"] = "20"
        cmd = ["ip", "netns", "exec", n] + (["chrt", "-f", "40"] if rt else []) + args
        p = subprocess.Popen(cmd, env=env, stdout=out, stderr=open(f"{tmp}/{n}.err", "a"), start_new_session=True); procs.append(p); return p
    share = subprocess.check_output(["bash", "-c", "ros2 pkg prefix rmw_zenoh_cpp || true"], text=True).strip()
    if rmw == "zenoh":
        # One router per computer; those of the Pi and the ground station connect to the Jetson.
        for n in dom:
            conf = f"{tmp}/{n}.json5"
            text = open(share + "/share/rmw_zenoh_cpp/config/DEFAULT_RMW_ZENOH_ROUTER_CONFIG.json5").read()
            env_over = 'listen/endpoints=["tcp/0.0.0.0:7447"]' + (';connect/endpoints=["tcp/10.0.0.1:7447"]' if n != "jetson" else "")
            if env_over: base["ZENOH_CONFIG_OVERRIDE"] = env_over
            else: base.pop("ZENOH_CONFIG_OVERRIDE", None)
            start(n, [share + "/lib/rmw_zenoh_cpp/rmw_zenohd"]); time.sleep(.5)
        base.pop("ZENOH_CONFIG_OVERRIDE", None)
    def bridge(n, topics):
        y = f"{tmp}/bridge_{n}.yaml"
        with open(y, "w") as f:
            f.write(f"name: bridge_{n}\ntopics:\n")
            for t, ty, a, b in topics: f.write(f"  {t}:\n    type: {ty}\n    from_domain: {a}\n    to_domain: {b}\n")
        exe = subprocess.check_output(["bash", "-c", "ros2 pkg prefix domain_bridge"], text=True).strip() + "/lib/domain_bridge/domain_bridge"
        start(n, [exe, y])
    if d > 1: bridge("jetson", [("pose", "geometry_msgs/msg/PoseStamped", 20, 10)])
    if d > 2: bridge("pi5", [("navigation", "nav_msgs/msg/Odometry", 10, 30), ("base_command", "geometry_msgs/msg/TwistStamped", 30, 10)])
    warm = 5; total = seconds + warm + 1
    w, h, c, hz = s.get("image", (1280, 720, 4, 0)); rel = str(int(s.get("reliable", 0)))
    main = start("pi4", [BIN, "pi4", str(total), f"{tmp}/pi4"])
    start("pi5", [BIN, "pi5", str(total + 2)])
    for i, v in enumerate(s.get("viewers", [])):
        start(v, [BIN, "viewer", str(total + 1), f"{tmp}/view{i}", rel], domain=dom["jetson"], rt=False)
    start("jetson", [BIN, "detector", str(total + 1)])
    if hz: start("jetson", [BIN, "jetson", str(total + 1), str(w), str(h), str(c), str(hz), rel], rt=False)
    if s.get("flood"):  # A second computer also sends to the Pi 4, so its switch port gets more than it can take.
        start("pi4", ["iperf3", "-s", "-1"], rt=False); time.sleep(.3)
        start("gcs", ["iperf3", "-c", "10.0.0.2", "-u", "-b", s["flood"], "-l", "1400", "-t", str(int(total))], rt=False)
    time.sleep(warm); a = {n: rx(n) for n in dom}; t0 = time.clock_gettime(time.CLOCK_MONOTONIC)
    time.sleep(seconds); b = {n: rx(n) for n in dom}; t1 = time.clock_gettime(time.CLOCK_MONOTONIC)
    ok = main.wait(20) == 0; time.sleep(1.5)
    for p in procs:
        try: os.killpg(p.pid, 9)
        except ProcessLookupError: pass
    out = {"ok": ok, "mbit": {n: round((b[n] - a[n]) * 8e-6 / (t1 - t0), 1) for n in dom}}
    data = {"loop": [], "pose": [], "image": []}
    for f in os.listdir(tmp):
        if f.startswith(("pi4", "view")) and not f.endswith((".err", ".json5")):
            for line in open(f"{tmp}/{f}"):
                k, x, y = line.split()
                if k in data and t0 < int(x) * 1e-9 < t1 - 0.3: data[k].append((int(y) - int(x)) * 1e-6)
    expect = {"loop": 200 * (t1 - t0 - .3), "pose": 30 * (t1 - t0 - .3), "image": hz * len(s.get("viewers", [])) * (t1 - t0 - .3)}
    for k, v in data.items():
        if expect[k]:
            r = {"lost": round(100 * max(0, 1 - len(v) / expect[k]), 2), "n": len(v)}
            if v: r.update({q: round(float(np.percentile(v, p)), 3) for q, p in (("p50", 50), ("p99", 99), ("p999", 99.9), ("max", 100))}, over5=round(100 * float(np.mean(np.array(v) > 5)), 2))
            out[k] = r
    sh(f"rm -rf {tmp}")
    return out

if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1]), float(sys.argv[2]), "try"), indent=None))
