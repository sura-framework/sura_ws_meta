"""campaign.py <suite> <repetitions> <seconds of this call>. It goes on where it was left."""
import json, os, sys, time, traceback
import system
B = dict(alpha="bus", every=4)
P5 = dict(hosts=["pi5"], load={"pi5": 5})
S = dict(hz=12, viewer=1, **B)
D2 = dict(domains=(10, 10, 20), unicast=True); D3 = dict(domains=(10, 30, 20), unicast=True); FL = dict(flood="450M")
SUITES = {"pi5": (25, {
    "hoy_sin_carga": {**P5, "load": {}}, "hoy": P5, "arreglo": {**P5, "alpha": "fix", "poll": 50},
    "hilo_bus": {**P5, **B}, "hilo_bus_fifo": {**P5, **B, "pi5_fifo": 40},
    "hilo_bus_nucleo": {**P5, **B, "pi5_loop_core": "3/0-2", "load_cores": "0-2"},
    "dos_procesos": {**P5, **B, "split": True}, "dos_procesos_fifo": {**P5, **B, "split": True, "pi5_fifo": 40},
    "hilo_bus_fifo_usb16": {**P5, **B, "pi5_fifo": 40, "usb": 16.0}}),
 "jetson": (20, {f"{m}{'_carga' if l else ''}": dict(hosts=["jetson"], jetson=m, load={"jetson": 5} if l else {}) for l in (0, 1) for m in ("separate", "container", "ipc")}),
 "red": (20, {
    "1dom": S, "1dom_uni": {**S, "unicast": True}, "2dom": {**S, "domains": (10, 10, 20)}, "2dom_uni": {**S, **D2},
    "2dom_uni_prio": {**S, **D2, "prio": True}, "3dom_uni": {**S, **D3}, "3dom_uni_prio": {**S, **D3, "prio": True},
    "1dom_satura": {**S, **FL}, "2dom_uni_satura": {**S, **D2, **FL}, "2dom_uni_prio_satura": {**S, **D2, "prio": True, **FL}}),
 "final": (20, {n + x: {**k, **y} for x, y in (("", {}), ("_dificil", {**FL, "load": {"pi4": 3, "pi5": 3}})) for n, k in (
    ("hoy", dict(hz=12, viewer=1)), ("hoy_driver", S),
    ("propuesta_sin_fifo", {**S, **D2, "jetson": "ipc"}), ("propuesta", {**S, **D2, "jetson": "ipc", "pi4_fifo": 40, "pi5_fifo": 40}))})}
if __name__ == "__main__":
    suite, reps, limit = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]); t0 = time.time(); seconds, configs = SUITES[suite]; names = list(configs)
    for r in range(reps):
        k = (3 * r) % len(names)
        for n in names[k:] + names[:k]:
            out = os.path.expanduser(f"~/res/sys/{suite}/{n}_r{r}")
            if os.path.exists(out + "/result.json"): continue
            if time.time() - t0 > limit: print("pending", r, n); sys.exit()
            try: system.run(configs[n], seconds, out)
            except Exception: traceback.print_exc()
    print("all done")
