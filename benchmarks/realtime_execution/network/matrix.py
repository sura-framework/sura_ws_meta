import json, random, sys, time, os
from run import run
V = {"viewers": ["gcs", "jetson"], "image": [1280, 720, 4, 20]}
SCENARIOS = {
 "quiet_1dom": {}, "quiet_2dom": {"domains": 2}, "quiet_3dom": {"domains": 3},
 "sat_1dom": V, "sat_1dom_unicast": {**V, "multicast": "spdp"},
 "sat_2dom": {**V, "domains": 2}, "sat_2dom_unicast": {**V, "domains": 2, "multicast": "spdp"},
 "sat_3dom_unicast": {**V, "domains": 3, "multicast": "spdp"},
 "sat_2dom_unicast_prio": {**V, "domains": 2, "multicast": "spdp", "qos": 1},
 "sat_1dom_snooping": {**V, "snooping": 1},
 "sat_fastdds": {**V, "rmw": "fastdds"}, "sat_zenoh": {**V, "rmw": "zenoh"},
 "quiet_fastdds": {"rmw": "fastdds"}, "quiet_zenoh": {"rmw": "zenoh"},
 "two_1dom": {**V, "flood": "200M"}, "two_1dom_prio": {**V, "flood": "200M", "qos": 1},
 "two_2dom": {**V, "flood": "200M", "domains": 2}, "two_2dom_prio": {**V, "flood": "200M", "domains": 2, "qos": 1},
 "two_2dom_unicast": {**V, "flood": "200M", "domains": 2, "multicast": "spdp"},
}
out, seconds, limit = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
done = {(json.loads(l)["name"], json.loads(l)["rep"]) for l in open(out)} if os.path.exists(out) else set()
begin = time.time()
for rep in range(1, int(sys.argv[4]) + 1):
    names = list(SCENARIOS); random.Random(rep).shuffle(names)
    for n in names:
        if len(sys.argv) > 5 and not n.startswith(sys.argv[5]): continue
        if (n, rep) in done: continue
        if time.time() - begin > limit: sys.exit(print("pending") or 0)
        try: r = run(SCENARIOS[n], seconds, "m")
        except Exception as e: r = {"ok": False, "error": repr(e)[:200]}; os.system("pkill -9 netbench; pkill -9 rmw_zenohd; pkill -9 iperf3; pkill -9 domain_bridge")
        with open(out, "a") as f: f.write(json.dumps({"name": n, "rep": rep, **r}) + "\n")
print("all done")
