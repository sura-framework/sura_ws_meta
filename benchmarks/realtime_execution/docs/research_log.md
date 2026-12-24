# Research log

Newest first. Every change to SURA, to the measuring tools or to the method that can affect a result
is written here, with its commit. Numbers go in the results, not here.

## Versions

| Version | Commits | State |
|---|---|---|
| V0 | `configs/v0.repos` (`main`, 2026-12-23) | Fixed |
| V0-Release | V0 with `-DCMAKE_BUILD_TYPE=Release` | Fixed |
| V1 | `configs/v1.repos` (`code-cleaning`, 2026-12-23) | Fixed |
| V2, V3, V4 | CPU partitioning, real-time scheduling, everything together | Not defined yet |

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
