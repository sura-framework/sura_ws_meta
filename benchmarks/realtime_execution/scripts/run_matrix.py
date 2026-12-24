#!/usr/bin/env python3
"""Repeat run_experiment.py on several versions, changing the order in each repetition.

    run_matrix.py <results> --repetitions 5 V0=/path/to/v0 V1=/path/to/v1 -- --duration 600

A version can have its own options after commas: V1-load=/path/to/v1,--load,4

What follows -- is passed to run_experiment.py. Each workspace is sourced by itself.
"""

import argparse
import os
import subprocess
import sys
import time


def temperature():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", encoding="utf-8") as file:
            return int(file.read()) / 1000
    except (OSError, ValueError):
        return None


def cool_down(limit, timeout=900):
    end = time.monotonic() + timeout
    while (value := temperature()) is not None and value > limit and time.monotonic() < end:
        time.sleep(5)


def main():
    own, extra = sys.argv[1:], []
    if "--" in own:
        extra = own[own.index("--") + 1:]
        own = own[:own.index("--")]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("versions", nargs="+", metavar="NAME=WORKSPACE")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--first", type=int, default=1, help="number of the first repetition")
    parser.add_argument("--cool-to", type=float, default=55.0,
                        help="wait for this temperature (C) before each run, if there is a sensor")
    arguments = parser.parse_args(own)

    versions = [item.split("=", 1) for item in arguments.versions]
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_experiment.py")
    failed = 0
    for repetition in range(arguments.first, arguments.first + arguments.repetitions):
        shift = (repetition - 1) % len(versions)
        for name, value in versions[shift:] + versions[:shift]:
            workspace, *options = value.split(",")
            cool_down(arguments.cool_to)
            result = subprocess.run(
                ["bash", "-c", 'source "$1/install/setup.bash" && shift && exec python3 "$@"', "bash",
                 workspace, script, name, workspace, arguments.results,
                 "--repetition", str(repetition), *options, *extra],
                check=False,
            )
            failed += result.returncode != 0
            time.sleep(3)
    sys.exit(f"{failed} runs failed." if failed else 0)


if __name__ == "__main__":
    main()
