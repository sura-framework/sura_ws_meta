# Split of the full system, cloud, 2026-12-25

147 valid runs of 20 s (25 s in `pi5`): `pi5` 45, `jetson` 30, `red` 40, `final` 32, plus one run with the cable
of the Pi 5 cut. Values in `summary.csv`. Analysis (Spanish): https://claude.ai/artifact/5d4k9VHMdmShyZnnxoLVMU

- Chosen: domain 10 for control, 20 for perception, data in unicast; one process on the Pi 5; camera and
  detector in one process on the Jetson; FIFO 40 for the command chain and for the rest of the Pi 5 process.
- Discarded: third domain, priority on the switch port, reserved core, Task Priority in its own process.
- Hard case (port of the Pi 4 saturated and CPU load): Task Priority to thrusters, P95 36.8 ms today,
  29.2 ms with only the driver corrected, 8.1 ms with the proposal. Without load the last two do not differ.
- Costs: +23 MiB on the Jetson; response of the Pi 4 loop P99 0.62 to 0.94 ms without load.
- The Alpha driver polls without pause (`seconds(1 / freq)` is an integer division) and its writes hold the loop at 63 Hz.
- With the cable cut, the thrusters keep the last command until the end of the run (10 s).
- A first Jetson campaign was discarded: OpenMP threads of OpenCV waited actively and made the separate
  process look worse. All the results here use `OMP_WAIT_POLICY=PASSIVE`.
- The step search looks 300 ms ahead: with the driver of today more than half of the steps are not seen, so
  its latency to the arms is a lower bound.
