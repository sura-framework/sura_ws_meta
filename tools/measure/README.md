# Measure SURA on the Raspberry Pi 4

`sura_measure.py` compares two versions of SURA on the robot computer. It only needs a sourced
ROS 2 workspace, so it works with any branch: copy the file and run it from the SURA container.

Use the same robot, sensors, power supply and room temperature for both versions, and wait until
the temperature is similar before each measurement.

```bash
sura shell
source install/setup.bash
```

## 1. Startup

With SURA stopped, run this first and then start SURA in another terminal:

```bash
python3 tools/measure/sura_measure.py startup bluerov --save main_startup.json
```

It shows how long the controllers take to be ready and how many seconds the CPU is over 90 %.

## 2. Normal operation

With SURA running for at least one minute:

```bash
python3 tools/measure/sura_measure.py run bluerov --save main_run.json
```

It shows the CPU and memory of each node, the lowest CPU frequency, the temperature, and the rate
and regularity of the main topics.

## 3. From a command to the thrusters

> **This test moves the thrusters.** Do it with the robot in the water and room around it, or with
> the thrusters disconnected. Keep the emergency stop at hand.

Activate the velocity mode with the teleop, release the joystick, and run:

```bash
python3 tools/measure/sura_measure.py latency bluerov --thrusters-can-move --save main_latency.json
```

It sends small changes of forward velocity (0.1 m/s) and measures how long the output of
`body_force` takes to change.

## Compare

Repeat the three steps with the other version and compare each pair of files:

```bash
python3 tools/measure/sura_measure.py compare main_run.json code_cleaning_run.json
```
