# Research log

Newest first. Every change to SURA, to the measuring tools or to the method that can affect a result
is written here, with its commit. Numbers go in the results, not here.

## Versions

| Version | Commits | State |
|---|---|---|
| V0 | `configs/v0.repos` (`main`, 2026-12-23) | Fixed |
| V0-Release | V0 with `-DCMAKE_BUILD_TYPE=Release` | Fixed |
| V1 | `configs/v1.repos` (`code-cleaning`, 2026-12-23) | Fixed |
| V2 | `configs/v2.repos` (V1 plus `core-partitioning`, 2026-12-24) | Fixed, cloud only |
| V2b | `configs/v2b.repos` (V1 plus the end of `core-partitioning`, 2026-12-24) | Fixed, cloud only |
| V2c | `configs/v2c.repos` (V1 plus the end of `core-partitioning`, 2026-12-24 17:00 UTC) | Fixed, cloud only |
| V3, V4 | Real-time scheduling, everything together | Not defined yet |

## From V0 to V1

What can change the measurements. The complete list is `git diff` between the two commits.

| Package | Change | Affects |
|---|---|---|
| All | Release build by default. V0 sets no build type, so it is built without optimisation | CPU, execution time |
| `sura_controllers` | A command between controllers is read in memory in the same cycle; it is still published | Latency |
| `sura_controllers`, configuration | The outer controllers are updated before the inner ones | Latency |
| `sura_controllers` | The arbitrator sends a command when it arrives. V0 waits for its timer (5 Hz) | Latency |
| `sura_controllers` | Telemetry is prepared only if somebody is subscribed; debug statistics are shared code | CPU |
| `sura_controllers` | No navigation for 0.5 s: zero force until it returns | Behaviour, only in that failure |
| `sura_hardware_interface` | No memory allocation or waiting in `read` and `write` | Execution time, jitter |
| `sura_hardware_interface` | DVL A50 reports are parsed without regular expressions | CPU, only with that DVL |
| `sura_hardware_interface` | **Simulation only:** the messages wake the thread instead of a 2 ms poll | CPU and latency in simulation |
| `sura_sensors` | Sensors are published from another thread | Execution time |
| `sura_bringup` | One process loads the controllers and the nodes start in stages | Start-up |
| `sura_cameras` | Images are processed only if somebody uses them | CPU with cameras (not measured) |

## From V1 to V2

| Package | Change |
|---|---|
| `sura_bringup` | Reads `cpu_partition` of `bringup_description.yaml` and gives its cores to each process when it starts. Without that section, nothing changes |
| `bluerov_description` | Core 1: control thread (`cpu_affinity`, a parameter `ros2_control` already has). Core 2: other threads of `ros2_control_node`, sensors and estimation. Core 3: arbitrator, watchdog, actions and mission. Core 0: diagnostics and the rest |

No control law, gain, rate or scheduling policy changes. Other programs of the computer can still use
the four cores: keeping them out needs the configuration of the system, which is not touched.

## From V1 to V2b

V2b replaces the partition of V2, which `core-partitioning` no longer has.

| Package | Change | Alone |
|---|---|---|
| `bluerov_description` | `cpu_affinity: 1`: the control thread always runs on core 1, and the others can use it too | `configs/v1_fixed.repos` |
| `sura_diagnostics` | The 11 diagnostics, the watchdog, the aggregator and the 6 throttles are nodes of one process | `configs/v1_merged.repos` |

Checked against V1 with simulated sensors: same nodes, topics, publishers, services, parameters and 52
diagnostics, plus the container and its three services. If that process dies, all of them are lost.

## From V1 to V2c

V2c is what `core-partitioning` has now. It keeps the diagnostics of V2b in one process, removes
`cpu_affinity`, and adds the proposals 3 and 7 approved by Salvador.

- **P3**, `sura_controllers`: the inputs of the controllers set `ignore_local_publications`. The
  commands between controllers already travel in memory, so DDS no longer delivers them again inside
  the process. The topics are published as before and other processes can still write to them.
  With Fast DDS there may be no gain: only CycloneDDS was measured.
- **P7**, `sura_imu`, `sura_localization`, `sura_navigator` and `sura_bringup`: the calibration
  filter, `imu_ned_to_enu`, `pressure_to_pose`, `enu_to_ned_odometry` and the navigator run in
  `localization_container`. It uses `component_container_isolated`: each node has its own thread,
  because `enu_to_ned_odometry` can wait up to 0.1 s for a transform. The launch files still start
  one process per node when they are used alone. If the container dies, the navigation is lost.
  `surface_fastlio.launch.py` still starts its own processes.

Checked against V1 with simulated sensors, both running at the same time: same nodes (plus the two
containers), 98 topics with the same publishers, subscribers and QoS, same services (plus those of
the containers), same parameters, same 52 diagnostics, same navigation rate and values. An external
process wrote to the input of `body_force` while the chain was writing it: 149 of 149 commands were
applied (150 of 150 in V1).

## Limitations

- A PC in the cloud is not a Raspberry Pi: another architecture, more memory, virtual cores shared
  with other machines. Its results give direction only and are never mixed with those of the Pi.
- In simulation the sensors and thrusters are ROS messages. The I2C and serial time of the robot is
  not there, and one change of V1 (the 2 ms poll) only helps in simulation.
- In simulation `write` publishes a message, directly in V0 and from another thread in V1. That part
  of the improvement of `write` and of the control thread does not exist on the robot. `update` is
  the same code on the robot.
- No cameras and no ArUco: the marker localization package is replaced by an empty one.
- The robot does not move: the workload is open loop. It measures timing, not control quality.
- ROS 2 comes from RoboStack in the cloud and from the SURA Docker image in the Raspberry Pi.
- `ros2_control_node` already asks for `SCHED_FIFO` priority 50 and gets it when it has permission,
  in V0 and V1. V3 cannot present that as new: it must start from this.
- The CPU of the computer until the measurement changes a lot between runs. Do not use it.
- With CycloneDDS and `ROS_LOCALHOST_ONLY=1`, SURA has more processes than CycloneDDS accepts by
  default and some nodes die. The study does not use that variable.

## Log

- 2026-12-25. Split of the full system (Pi 4, Pi 5, Jetson) tried in the cloud with `full_system`: 147
  valid runs. Chosen: two domains, unicast data, one process on the Pi 5 and one on the Jetson, FIFO 40
  in the command chain. The priority on the switch port, chosen on 2026-12-24, is dropped: with unicast it
  improves nothing. Results in `reports/2026-12-25_cloud_full_system`.
- 2026-12-25. Found: the Alpha driver polls without pause and holds Task Priority at 63 Hz instead of 200;
  the vehicle keeps the last velocity command if the link with the Pi 5 is cut. Nothing changed in the
  repositories of the robot.
- 2026-12-24. Memory of V2c for 30 minutes with load, one run, a sample every 10 s
  (`reports/2026-12-24_cloud_screening/memory_30min.txt`: sample, process, pid, anonymous memory in
  KiB). The 15 processes grow about 145 KiB per minute, with drops, and then stop, 1.1 to 2.3 MiB
  higher. 11 of them had been flat for 3 to 9 minutes at the end. `ros2_control_node`,
  `localization_container` and two static transforms for 2 minutes or less, so it is not
  confirmed for them. The cause is not known. Memory has to be compared after the first half hour, and
  the run of 8 hours on the Raspberry Pi is still needed.
- 2026-12-24. Cloud screening of V2c, to choose what is worth measuring on the Raspberry Pi. Results in
  `reports/2026-12-24_cloud_screening`. Priorities and cores: 6 configurations with load, 5 repetitions
  of 40 s, 30 of 30 runs valid. `SCHED_FIFO` 40 for the arbitrator, the localization and the
  communication threads of `ros2_control_node` (`--chain-fifo 40`) lowers setpoint to thrusters, P95, by
  12 % (p = 0.015) and the time waiting for a core by 48 %; the execution of the loop rises from 75 to
  116 us. Reserving cores (`chain.json`, load kept out) delays the wake-up from 28 to 82 us. With
  `SCHED_DEADLINE` (`--loop-deadline`) the loop wakes up 1.2 ms late: discarded as applied here, from
  outside. No configuration improves the tail of the loop in a demonstrable way.
- 2026-12-24. **`lock_memory` must be written in the configuration of every version.** By default
  `ros2_control_node` enables it only with a real-time kernel, so changing the kernel would change two
  things. Locked, that process grows from 49 to 449 MiB (118 with stacks of 1 MiB, `ulimit -s 1024`).
- 2026-12-24. Network in namespaces of one PC (`network/`): 17 cases, 5 repetitions of 10 s. With two
  subscribers CycloneDDS sends the images by multicast and they fill the port of the Pi 4. Unicast data,
  or two domains plus priority, keep the control loop between the two Pi at 0.46 ms; two domains alone
  do not. A third domain costs 0.24 ms. IGMP snooping does not stop the images, because discovery uses
  the same multicast group.
- 2026-12-24. The control loop of V2c asks for memory about 63 times per cycle
  (`instrumentation/allocation_counter.c`, loaded with `EXTRA_PRELOAD=:/path/to/library.so`).
- 2026-12-24. Cloud campaign V2c: V1, `Base` (`v1_merged.repos`: only the diagnostics merged),
  `P3` (`v2c_p3.repos`: Base and proposal 3), `P7` (`v2c_p7.repos`: Base and proposal 7) and V2c (the
  three), with and without load, 5 repetitions of 40 s, 50 of 50 runs valid. Results in
  `reports/2026-12-24_cloud_v2c`. The changes in its tables are against V1; the ones below are
  against Base, without load / with load, with the p of Welch.
  - **P3**: CPU of `ros2_control_node` -35 % / -49 % (p < 0.001), CPU of SURA -15 % (p = 0.008) /
    -23 % (p = 0.004). With load, the median execution of the cycle falls 30 % (109 to 76 us,
    p < 0.001) and its P99.9 26 % (p = 0.04). Without load the cycle does not change, and `write`
    takes 2 us more (p = 0.02). The reason of that difference has not been studied.
  - **P7**: 4 processes and 40 threads less, memory -10 % (p < 0.001), context switches -21 % / -15 %
    (p < 0.001), CPU of SURA -10 % (p = 0.02) / -11 % (p = 0.08, not conclusive). The control loop
    does not change.
  - **V2c against V1**: CPU of SURA -36 % / -46 %, memory -43 % (418 to 240 MiB), threads -50 %,
    context switches -55 % (p < 0.001). The worst response with load falls on average (8.3 to 3.2 ms)
    but it is not conclusive (p = 0.11). No latency from a sensor or a setpoint to the thrusters
    changes in a demonstrable way. The start takes 0.2 s more (p = 0.06).
- 2026-12-24. Cloud campaign V2b against V1, with each change alone, with and without load:
  5 repetitions of 40 s, 40 of 40 runs valid. Results in `reports/2026-12-24_cloud_v2b`. Without load,
  one process for the diagnostics lowers the CPU of SURA by 22 % (p = 0.003), its memory by 36 %, its
  threads by 42 % and its context switches by 37 %; with load the savings are similar. The control
  loop does not change in a demonstrable way. **Fixing the control thread to a core gives no
  measurable benefit**: the hint of the campaign of the wake-up was not repeated.
- 2026-12-24. Why V2 wakes the control thread later: 25 of 25 runs valid, 25 s each, without load.
  Results in `reports/2026-12-24_cloud_wakeup`. With the partition, core 1 is busy 5 % of the time
  and sleeps between cycles; waking it is what costs. `V2-awake` keeps it busy with a program of the
  lowest priority (`--keep-awake`, only to diagnose): the median wake-up falls from 40 to 13 us.
  `fixed` (`control_fixed.json`: the control thread always on core 1, but the core is not reserved)
  wakes in 25 us, as V1 (32, not significant), and its P99.9 is lower than in V1 (207 against 364).
  `pool` does not improve the wake-up. The computer was slower than in the other campaigns: compare
  only inside this one. `fixed` has not been measured with load.
- 2026-12-24. Cloud campaign V2 against V1: 5 repetitions of 40 s without load, with load in any core
  and, only V2, with the load kept in cores 0 and 3. 25 of 25 runs valid. Results in
  `reports/2026-12-24_cloud_v2`. **V2 does not show a demonstrated improvement of the control loop.**
  With load, the worst response is lower on average (4.3 to 2.0 ms) but the runs vary too much
  (Welch p = 0.29), so the clear reduction of the campaign of partitions was not repeated. Only the
  way through the arbitrator is better in both cases (0.51 to 0.35 ms without load). Without load the
  median wake-up (18.5 to 29 µs), the context switches (+19 %) and the start (+0.24 s) are worse.
  Runs of 40 s have too few slow cycles to compare tails: use at least 10 minutes on the Pi 4.
- 2026-12-24. The generator of simulated sensors (`workload`) always runs with `SCHED_FIFO` 20 from
  now on, so that the load does not delay the sensors themselves. In the campaign of partitions it
  had that priority in all the runs except the version `none` without load: **the comparison without
  load of that campaign is not valid** and is not used. The first campaign ran without priority in
  every version, so its comparison is fair, but its latencies cannot be mixed with later ones.
- 2026-12-24. Partition chosen for V2: `four_cores`, with `robot_watchdog` moved to core 3. It is not
  distinguishable from `control_estimation` with these data. What
  improves with load is the worst observed response; the median wake-up is worse in the four
  partitions. Giving a core to the control thread alone (`control`) improves nothing.
- 2026-12-24. Cloud campaign of partitions on V1, applied from outside (`configs/cpu_partitioning`):
  none and four partitions, with load (5 repetitions) and without it (3), 40 s each. 40 of 40 runs
  valid. Results with load in `reports/2026-12-24_cloud_partitions`. In the runs with partition the load was also kept in some cores, so the partition and the
  confinement of the load are not separated there.
- 2026-12-24. Cloud campaign V0, V0-Release and V1: 5 repetitions, order rotated, 60 s each after a
  40 s warm-up, 30 latency trials of each kind. 15 of 15 runs valid. Results in
  `reports/2026-12-24_cloud`. It is shorter than the protocol of the paper (10 minutes per run),
  because its only purpose is to try the method and to see the direction of the change.
- 2026-12-24. Cost of the probe, measured apart with the same clock readings: 0.7 µs per cycle on
  the cloud computer. It must be measured again on the Raspberry Pi.
- 2026-12-23. V0 and V1 fixed by Salvador: `main` and `code-cleaning`. Target: Raspberry Pi 4, 1 GB.
- 2026-12-23. The probe reads the control loop from outside (`LD_PRELOAD`), so V0 is measured
  without changing it.
- 2026-12-23. V0-Release added, to separate the compiler from the new code.
