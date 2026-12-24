#!/usr/bin/env python3
"""Turn the raw experiments into tables and figures. Everything comes from the measured files.

    analyse.py <folder with experiments> <output folder> [--versions V0 V0-Release V1]

The first version is the reference of the percentages. Needs numpy, scipy and matplotlib.
"""

import argparse
import csv
import json
import os
import sys

import matplotlib
import numpy as np
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#6a4ce2"]
STYLES = ["-", "--", "-.", ":", (0, (5, 1))]
RECORD = np.dtype([(name, "<i8") for name in (
    "deadline", "wake", "read_start", "read_end", "update_start", "update_end",
    "write_start", "write_end", "cpu_wake", "cpu_end")])
HEADER_BYTES = 32

# name: (label, unit, lower is better)
METRICS = {
    "cpu_total": ("CPU of all SURA", "% of one core", True),
    "cpu_control_process": ("CPU of ros2_control_node", "% of one core", True),
    "cpu_control_thread": ("CPU of the control thread", "% of one core", True),
    "cpu_first_seconds": ("CPU used by the computer until the measurement", "s", True),
    "controllers_active": ("Start until the control chain is active", "s", True),
    "processes": ("Processes", "", True),
    "threads": ("Threads", "", True),
    "memory": ("Memory (PSS)", "MiB", True),
    "switches": ("Context switches", "1/s", True),
    "migrations": ("Core migrations", "1/s", True),
    "faults": ("Minor page faults", "1/s", True),
    "wait": ("Time waiting for a core", "ms/s", True),
    "execution_p50": ("Cycle execution, median", "µs", True),
    "execution_p99": ("Cycle execution, P99", "µs", True),
    "execution_p999": ("Cycle execution, P99.9", "µs", True),
    "execution_max": ("Cycle execution, maximum observed", "µs", True),
    "read_p50": ("read(), median", "µs", True),
    "update_p50": ("update(), median", "µs", True),
    "write_p50": ("write(), median", "µs", True),
    "wakeup_p50": ("Wake-up latency, median", "µs", True),
    "wakeup_p99": ("Wake-up latency, P99", "µs", True),
    "wakeup_p999": ("Wake-up latency, P99.9", "µs", True),
    "response_p99": ("Response time, P99", "µs", True),
    "response_p999": ("Response time, P99.9", "µs", True),
    "response_max": ("Response time, maximum observed", "µs", True),
    "jitter_std": ("Period, standard deviation", "µs", True),
    "frequency": ("Control frequency", "Hz", False),
    "misses": ("Cycles over 5 ms", "%", True),
    "setpoint_p50": ("Pose setpoint to thrusters, median", "ms", True),
    "setpoint_p95": ("Pose setpoint to thrusters, P95", "ms", True),
    "arbitrator_p50": ("Command through the arbitrator, median", "ms", True),
    "arbitrator_p95": ("Command through the arbitrator, P95", "ms", True),
    "navigation_p50": ("Pressure to navigation, median", "ms", True),
    "navigation_p95": ("Pressure to navigation, P95", "ms", True),
    "sensor_p50": ("Pressure to thrusters, median", "ms", True),
    "sensor_p95": ("Pressure to thrusters, P95", "ms", True),
    "navigation_rate": ("Navigation frequency", "Hz", False),
    "thruster_rate": ("Thruster command frequency", "Hz", False),
}


def load(folder, name):
    with open(os.path.join(folder, name), encoding="utf-8") as file:
        return json.load(file)


def load_loop(folder, start, end):
    """Cycles measured between two monotonic times, in seconds. None without the probe."""
    path = os.path.join(folder, "loop.bin")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as file:
        header = file.read(HEADER_BYTES)
        size, _, count = np.frombuffer(header[8:32], "<i8")
        if header[:7] != b"SURALP1" or size != RECORD.itemsize:
            raise ValueError(f"{path}: unknown format")
        cycles = np.fromfile(file, RECORD, count)
    inside = (cycles["read_start"] >= start * 1e9) & (cycles["read_start"] <= end * 1e9)
    return cycles[inside]


def valid(values):
    return np.array([value for value in values if value is not None], dtype=float)


def analyse(folder):
    details = load(folder, "metadata.json")
    before, after = load(folder, "before.json"), load(folder, "after.json")
    computer = load(folder, "computer.json")
    seconds = after["time"] - before["time"]
    values, series, per_process = {}, {}, {}

    totals = dict.fromkeys(
        ("cpu_ns", "wait_ns", "switches", "preemptions", "minor_faults", "migrations"), 0)
    threads = 0
    for pid, process in after["processes"].items():
        old = before["processes"].get(pid, {"threads": {}})["threads"]
        cpu = 0
        for tid, thread in process["threads"].items():
            threads += 1
            for key in totals:
                change = (thread[key] or 0) - (old.get(tid, {}).get(key) or 0)
                totals[key] += change
                cpu += change if key == "cpu_ns" else 0
        name = process["name"]
        item = per_process.setdefault(name, {"cpu_percent": 0.0, "memory_mib": 0.0})
        item["cpu_percent"] += cpu / seconds / 1e7
        item["memory_mib"] += process["pss_kib"] / 1024
    values["cpu_total"] = totals["cpu_ns"] / seconds / 1e7
    values["cpu_control_process"] = per_process.get("ros2_control_node", per_process.get(
        "controller_manager", {})).get("cpu_percent", float("nan"))
    values["processes"] = len(after["processes"])
    values["threads"] = threads
    values["memory"] = sum(item["memory_mib"] for item in per_process.values())
    values["switches"] = (totals["switches"] + totals["preemptions"]) / seconds
    values["migrations"] = totals["migrations"] / seconds
    values["faults"] = totals["minor_faults"] / seconds
    values["wait"] = totals["wait_ns"] / seconds / 1e6

    ticks = [sample for sample in computer if sample["time"] <= before["time"]]
    if len(ticks) > 1:
        busy = [sum(t["cpu_ticks"]["cpu"][i] for i in (0, 1, 2, 5, 6)) for t in (ticks[0], ticks[-1])]
        values["cpu_first_seconds"] = (busy[1] - busy[0]) / 100.0

    cycles = load_loop(folder, before["time"], after["time"])
    if cycles is not None and len(cycles) > 10:
        known = cycles[cycles["deadline"] > 0]
        execution = (cycles["cpu_end"] - cycles["cpu_wake"]) / 1e3
        response = (known["write_end"] - known["deadline"]) / 1e3
        wakeup = (known["wake"] - known["deadline"]) / 1e3
        period = np.diff(cycles["read_start"]) / 1e3
        series.update(execution=execution, response=response, wakeup=wakeup, period=period)
        for name, data in (("execution", execution), ("wakeup", wakeup), ("response", response)):
            for label, point in (("p50", 50), ("p99", 99), ("p999", 99.9)):
                values[f"{name}_{label}"] = np.percentile(data, point)
            values[f"{name}_max"] = data.max()
        for step in ("read", "update", "write"):
            values[f"{step}_p50"] = np.median(cycles[f"{step}_end"] - cycles[f"{step}_start"]) / 1e3
        values["jitter_std"] = period.std()
        values["frequency"] = 1e6 / period.mean()
        values["misses"] = 100.0 * np.mean(response > 5000.0)
        values["cpu_control_thread"] = execution.sum() / seconds / 1e4
        series["cycle_time"] = (cycles["read_start"] - cycles["read_start"][0]) / 1e9

    path = os.path.join(folder, "workload.json")
    if os.path.exists(path):
        work = load(folder, "workload.json")
        values["controllers_active"] = work["active_ms"] / 1000.0
        for name, key in (("setpoint", "setpoint_to_thrusters_ms"), ("arbitrator", "arbitrator_ms"),
                          ("navigation", "pressure_to_navigation_ms"),
                          ("sensor", "pressure_to_thrusters_ms")):
            data = valid(work[key])
            series[name] = data
            values[f"{name}_missed"] = len(work[key]) - len(data)
            if len(data):
                values[f"{name}_p50"], values[f"{name}_p95"] = np.percentile(data, [50, 95])
        for name, key in (("navigation_rate", "navigation_period_ms"),
                          ("thruster_rate", "thrusters_period_ms")):
            if work[key]:
                values[name] = 1000.0 / np.mean(work[key])
    return {"details": details, "values": values, "series": series, "processes": per_process}


def interval(samples):
    """Mean and half width of its 95 % confidence interval across independent runs."""
    samples = np.array(samples, dtype=float)
    if len(samples) < 2:
        return samples.mean(), float("nan")
    return samples.mean(), stats.t.ppf(0.975, len(samples) - 1) * stats.sem(samples)


def table(runs, versions, output):
    rows = []
    for name, (label, unit, _) in METRICS.items():
        row = {"metric": name, "description": label, "unit": unit}
        reference = None
        for version in versions:
            samples = [run["values"][name] for run in runs[version] if name in run["values"]]
            if not samples:
                continue
            mean, half = interval(samples)
            row.update({f"{version} mean": mean, f"{version} ci95": half,
                        f"{version} min": min(samples), f"{version} max": max(samples),
                        f"{version} runs": len(samples)})
            if version == versions[0]:
                reference = samples
            elif reference and np.mean(reference):
                row[f"{version} change %"] = 100.0 * (mean / np.mean(reference) - 1.0)
                if len(samples) > 1 and len(reference) > 1 and (np.ptp(samples) or np.ptp(reference)):
                    row[f"{version} p-value (Welch)"] = stats.ttest_ind(
                        samples, reference, equal_var=False).pvalue
        rows.append(row)
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with open(os.path.join(output, "summary.csv"), "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, columns)
        writer.writeheader()
        writer.writerows(rows)

    lines = ["| Metric | " + " | ".join(versions) + " | " +
             " | ".join(f"{v} change" for v in versions[1:]) + " |",
             "|---" * (2 * len(versions)) + "|"]
    for row in rows:
        if f"{versions[0]} mean" not in row:
            continue
        cells = [f"{row['description']} ({row['unit']})" if row["unit"] else row["description"]]
        for version in versions:
            mean, half = row.get(f"{version} mean", np.nan), row.get(f"{version} ci95", np.nan)
            cells.append(f"{mean:.4g} ± {half:.2g}")
        cells += [f"{row.get(f'{version} change %', np.nan):+.1f} %" for version in versions[1:]]
        lines.append("| " + " | ".join(cells) + " |")
    with open(os.path.join(output, "summary.md"), "w", encoding="utf-8") as file:
        file.write("Mean of the runs ± half width of the 95 % confidence interval.\n\n")
        file.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def name_versions(axis, positions, versions):
    axis.set_xticks(positions, versions, fontsize=8)
    if sum(map(len, versions)) > 20:
        axis.tick_params(axis="x", labelrotation=90)


def save(figure, output, name):
    figure.tight_layout()
    for extension in ("pdf", "svg", "png"):
        figure.savefig(os.path.join(output, f"{name}.{extension}"), dpi=200)
    plt.close(figure)


def tail_figure(runs, versions, output, name, label, limit=None):
    """Complementary distribution of all the cycles: it shows how rare the slow ones are."""
    figure, axis = plt.subplots(figsize=(5.2, 3.4))
    for colour, style, version in zip(COLOURS, STYLES, versions):
        parts = [run["series"][name] for run in runs[version] if name in run["series"]]
        if parts:
            data = np.sort(np.concatenate(parts))
            axis.plot(data, 1.0 - np.arange(len(data)) / len(data), linestyle=style,
                      color=colour, linewidth=1.8, label=version)
    axis.set(xscale="log", yscale="log", xlabel=label, ylabel="Fraction of samples above")
    if limit:
        axis.axvline(limit, color="#52514e", linewidth=1)
        axis.annotate("period", (limit, 1), xytext=(-4, -10), textcoords="offset points",
                      ha="right", fontsize=8, color="#52514e")
    axis.legend(frameon=False)
    save(figure, output, f"tail_{name}")


def latency_figure(runs, versions, output):
    names = [("setpoint", "Setpoint to\nthrusters"), ("arbitrator", "Through the\narbitrator"),
             ("navigation", "Pressure to\nnavigation"), ("sensor", "Pressure to\nthrusters")]
    figure, axes = plt.subplots(1, len(names), figsize=(9.5, 3.4))
    for axis, (name, title) in zip(axes, names):
        data = [np.concatenate([run["series"].get(name, []) for run in runs[v]]) for v in versions]
        boxes = axis.boxplot(data, widths=0.55, whis=(5, 95), showfliers=False, patch_artist=True,
                             medianprops={"color": "#0b0b0b", "linewidth": 1.6})
        for box, colour in zip(boxes["boxes"], COLOURS):
            box.set(facecolor=colour, edgecolor="#52514e", linewidth=0.8)
        for i, values in enumerate(data, 1):
            axis.annotate(f"{np.median(values):.3g}", (i, np.percentile(values, 95)), xytext=(0, 4),
                          textcoords="offset points", ha="center", fontsize=8)
        axis.set_title(title, fontsize=10)
        name_versions(axis, range(1, len(versions) + 1), versions)
        axis.set_ylim(bottom=0)
    axes[0].set_ylabel("Latency (ms), label: median")
    save(figure, output, "latency")


def bar_figure(runs, versions, output):
    names = ["cpu_total", "cpu_control_process", "execution_p50", "memory", "switches"]
    figure, axes = plt.subplots(1, len(names), figsize=(11, 3.2))
    for axis, name in zip(axes, names):
        for i, version in enumerate(versions):
            samples = [run["values"][name] for run in runs[version] if name in run["values"]]
            if not samples:
                continue
            mean, half = interval(samples)
            axis.bar(i, mean, 0.6, color=COLOURS[i],
                     yerr=None if np.isnan(half) else half, ecolor="#0b0b0b", capsize=3)
            axis.annotate(f"{mean / 1000:.3g}k" if mean >= 1000 else f"{mean:.3g}", (i, mean + (0 if np.isnan(half) else half)),
                          xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8)
        label, unit, _ = METRICS[name]
        axis.set_title(label, fontsize=9)
        axis.set_ylabel(unit)
        name_versions(axis, range(len(versions)), versions)
        axis.margins(y=0.15)
    save(figure, output, "resources")


def time_figure(runs, versions, output):
    figure, axes = plt.subplots(len(versions), 1, figsize=(7, 1.7 * len(versions)),
                                sharex=True, sharey=True, squeeze=False)
    for axis, colour, version in zip(axes[:, 0], COLOURS, versions):
        run = runs[version][0]
        if "response" in run["series"]:
            times = run["series"]["cycle_time"][-len(run["series"]["response"]):]
            axis.plot(times, run["series"]["response"], ".", markersize=1.5, color=colour)
        axis.set_yscale("log")
        axis.set_title(version, fontsize=9, loc="left")
        axis.set_ylabel("Response (µs)")
    axes[-1, 0].set_xlabel("Time (s)")
    save(figure, output, "response_over_time")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("output")
    parser.add_argument("--versions", nargs="+", default=["V0", "V0-Release", "V1"])
    arguments = parser.parse_args()
    os.makedirs(arguments.output, exist_ok=True)

    runs = {version: [] for version in arguments.versions}
    platforms = set()
    for name in sorted(os.listdir(arguments.results)):
        folder = os.path.join(arguments.results, name)
        if not os.path.exists(os.path.join(folder, "metadata.json")):
            continue
        run = analyse(folder)
        version = run["details"]["arguments"]["version"]
        if version in runs and run["details"]["valid"]:
            platforms.add(run["details"]["platform"])
            runs[version].append(run)
    versions = [version for version in arguments.versions if runs[version]]
    if not versions:
        sys.exit("No valid experiments.")
    if len(platforms) > 1:
        sys.exit(f"The folder mixes platforms, compare them separately: {sorted(platforms)}")

    plt.rcParams.update({
        "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "axes.axisbelow": True, "grid.color": "#e4e3df", "grid.linewidth": 0.6, "svg.fonttype": "none",
        "pdf.fonttype": 42})
    table(runs, versions, arguments.output)
    tail_figure(runs, versions, arguments.output, "execution", "Cycle execution time (µs)")
    tail_figure(runs, versions, arguments.output, "response", "Response time of the cycle (µs)", 5000)
    tail_figure(runs, versions, arguments.output, "wakeup", "Wake-up latency (µs)")
    bar_figure(runs, versions, arguments.output)
    time_figure(runs, versions, arguments.output)
    if any("setpoint" in run["series"] for run in runs[versions[0]]):
        latency_figure(runs, versions, arguments.output)

    processes = {}
    for version in versions:
        for name in {name for run in runs[version] for name in run["processes"]}:
            items = [run["processes"].get(name, {"cpu_percent": 0, "memory_mib": 0})
                     for run in runs[version]]
            processes.setdefault(name, {})[version] = [
                float(np.mean([item[key] for item in items])) for key in ("cpu_percent", "memory_mib")]
    with open(os.path.join(arguments.output, "processes.csv"), "w", encoding="utf-8") as file:
        file.write("process," + ",".join(f"{v} cpu %,{v} memory MiB" for v in versions) + "\n")
        for name, item in sorted(processes.items(), key=lambda x: -max(v[0] for v in x[1].values())):
            cells = [f"{x:.2f}" for v in versions for x in item.get(v, (float("nan"),) * 2)]
            file.write(name + "," + ",".join(cells) + "\n")


if __name__ == "__main__":
    main()
