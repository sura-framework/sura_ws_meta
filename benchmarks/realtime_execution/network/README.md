# Distributed traffic of SURA on one switch

Four network namespaces of one PC stand for the Jetson, the Raspberry Pi 4 and 5 and the ground
station. A bridge that does not filter multicast stands for the switch. `netbench` sends the same
kind of traffic as SURA: navigation at 200 Hz, the base command that answers it, the pose at 30 Hz
and raw images.

```bash
colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release && source install/setup.bash
python3 matrix.py results.jsonl 10 560 5     # seconds per run, limit of this call, repetitions
python3 summary.py results.jsonl             # repeat matrix.py until it prints "all done"
```

It needs root, `iproute2`, `iptables`, `iperf3`, `domain_bridge` and the three RMW packages. The
namespaces are called `jetson`, `pi4`, `pi5` and `gcs`; `topo.sh down` deletes them.

- The ports go at 400 Mbit/s, not at 1000, so that the network and not the processor is the limit.
  Queues are scaled to hold the same milliseconds as 512 kB at 1 Gbit/s.
- `loop`: navigation from the Pi 4 to the Pi 5 and command back. `pose`: Jetson to Pi 4.
- `sat_*`: the images alone fill the link of the Jetson. `two_*`: the ground station also sends
  200 Mbit/s to the Pi 4, so its port receives more than it can take.
- `*_prio`: hosts and switch send the control first. CycloneDDS receives on random ports by default;
  `ParticipantIndex=auto` makes it use the ports of its domain, which is how the control is told apart.
- The processes of the Pi run with `SCHED_FIFO` 40, because here all the computers share four cores.
