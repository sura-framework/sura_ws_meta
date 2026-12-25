# Full system: Pi 4, Pi 5 and Jetson on one virtual switch

Runs the real SURA, Task Priority, Alpha driver and ArUco detector in three network namespaces of one
computer. The ZED, the arms and the vehicle hardware are simulated, and the three share the same
cores, so only comparisons between configurations are meaningful.

- `system.py`: starts one configuration and measures it (`DEFAULT` lists the options).
- `campaign.py <suite> <repetitions> <seconds>`: suites `pi5`, `jetson`, `red` and `final`; it resumes where it stopped.
- `table.py <suite> <metrics> [reference]`: mean, deviation and Welch test against a reference.
- `cut.py`: pulls the cable of the Pi 5 in the middle of a run.
- `src/sysbench`: simulated ZED, simulated arms on pseudo terminals and the measuring nodes.
  `serialshim` models the 115200 baud line and its 4 KiB queue.
- `alpha_driver_experiment.patch`: switches of the Alpha driver used here (`ALPHA_MODE` today, fix or
  bus). It is an experiment, not a proposal of final code.

The paths are those of the cloud container: `~/ws` (SURA), `~/pi5` (Task Priority, Alpha and
aruco_opencv), `~/net` (the folder `network`) and `~/sys` (this folder). `pi5.urdf` is generated from
`dual.xacro` and is not included.
