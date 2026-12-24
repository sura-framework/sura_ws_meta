# Real-time execution study

Results until now, all of them on a cloud computer and only indicative: `reports/2026-12-24_cloud`
(V0 and V1), `reports/2026-12-24_cloud_partitions` (ways to split the cores),
`reports/2026-12-24_cloud_v2` (V1 and V2), `reports/2026-12-24_cloud_v2b` (V1 and V2b),
`reports/2026-12-24_cloud_v2c` (V1 and V2c, the current one) and
`reports/2026-12-24_cloud_screening` (priorities, cores and network, all with V2c). The network
tests have their own instructions in `network/README.md`.

Measures how each version of SURA uses the computer, for the paper. The same scripts work on a
Raspberry Pi 4 and on a PC. SURA itself is not modified to be measured.

| Version | What it is | Commits |
|---|---|---|
| V0 | Original SURA (`main`), built as its README says | `configs/v0.repos` |
| V0-Release | The same code as V0, built with `-O3` | `configs/v0.repos` |
| V1 | Refactored SURA (`code-cleaning`) | `configs/v1.repos` |
| V2 | V1 with a partition of the processor cores (first commits of `core-partitioning`) | `configs/v2.repos` |
| V2b | V1 with the control thread fixed to a core and the diagnostics in one process | `configs/v2b.repos` |
| V2c | V1 with the diagnostics in one process, the localization in another, and no local commands through DDS (current `core-partitioning`) | `configs/v2c.repos` |

V0-Release separates two effects: V1 builds in Release mode by default and V0 does not, so part of
the change from V0 to V1 comes from the compiler and not from the new code.

`docs/research_log.md` has the decisions, the limitations and the history of the measurements.

## What is measured

- **Control loop**, every cycle: when it had to start, when it started, `read`, `update`, `write`
  and CPU time of the thread. `instrumentation/sura_benchmark` records it with `LD_PRELOAD`, in
  memory. Execution time is CPU time; response time goes from the planned start to the end of
  `write`.
- **Computer**: CPU, time waiting for a core, context switches, migrations, page faults, scheduling
  policy and memory of every thread or process of SURA. Per second: CPU per core, frequency,
  temperature and throttling.
- **Latency**, in simulation only: pose setpoint to thrusters, command through the arbitrator, and
  pressure sensor to navigation and to thrusters.

The maximum is the largest value observed. It is not a proven worst case.

## Run it

1. Prepare one folder per version, and build it with the benchmark package inside:

   ```bash
   mkdir -p v1/src && vcs import v1/src < configs/v1.repos
   cp -r instrumentation/sura_benchmark v1/src/
   cd v1 && colcon build --cmake-args -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release
   ```

   For V0, build without `-DCMAKE_BUILD_TYPE=Release`. V0 also needs
   `cirtesu_tank_aruco_localization`, which is not in the manifest because the repository is
   private. On a Raspberry Pi with 1 GB of memory, add `--parallel-workers 1` and swap space.

2. Without the robot, with simulated sensors (no thruster moves). In
   `bluerov_description/config/bringup_description.yaml` of both versions set `environment: sim`
   and `localization: real`, so that the EKF runs:

   ```bash
   python3 scripts/run_matrix.py results/raw V0=$PWD/v0 V1=$PWD/v1 --repetitions 5 \
     -- --platform pi4 --duration 600
   ```

3. On the robot, with the real sensors. Nothing is activated and nothing moves by itself: choose the
   control mode with the teleop during the warm-up, and use the same one in every version:

   ```bash
   python3 scripts/run_experiment.py V1 $PWD/v1 results/raw --real --platform robot \
     --warm-up 90 --duration 600
   ```

   To compete for the processor, `--load 5` starts five workers of `stress-ng` (four of CPU and one
   of memory) during the measurement. `--partition` tries a file of `configs/cpu_partitioning` on a
   version that has no partition of its own, without changing it. The load then uses the cores that
   the file gives it; `--load-cores "0 3"` chooses them, and by default it uses all of them. In `run_matrix.py` both can be
   given to one version only, after commas: `V1-load=$PWD/v1,--load,5`.

4. Tables (CSV, Markdown) and figures (PDF, SVG, PNG):

   ```bash
   python3 analysis/analyse.py results/raw results/processed --versions V0 V1
   ```

Each run is a folder with its metadata (commits, build flags, kernel, RMW, governor), the raw cycles
(`loop.bin`) and the log of SURA. Do not mix computers in one folder. Raw results are not committed.
