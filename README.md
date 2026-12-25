# SURA: Surface and Underwater Robotic Architecture 🌊🤖

`sura_ws_meta` describes the SURA ROS 2 workspace architecture and tracks its
repository composition through `vcstool`.

SURA stands for **Surface and Underwater Robotic Architecture**. There is also a
small Valencian wink in the name: _sura_ means "it floats". Quite convenient
for robots that are expected to float, dive, resurface, and generally avoid
doing their finest impression of a brick.

SURA is intended for commercial surface and underwater robots, such as the
[BlueROV2](https://bluerobotics.com/store/rov/bluerov2/) and the
[BlueBoat](https://bluerobotics.com/store/boat/blueboat/blueboat/), and also for
custom underwater vehicles and custom surface vehicles developed for research,
experimental validation, and field operations. The architecture is fully native
in [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/) and is organized as a set of
independent packages that can be reused, replaced, or extended depending on the
vehicle.

At the moment, the hardware layer is designed around the
[`sura_hardware_interface`](https://github.com/sura-framework/sura_hardware_interface)
package, working with a [Raspberry Pi](https://www.raspberrypi.com/) and the
Blue Robotics
[Navigator Flight Controller](https://bluerobotics.com/store/comm-control-power/elec-packages/navigator/).
The architecture is meant to keep growing, so more sensors, more actuators, new
payloads, and vehicle-specific interfaces can be integrated without redesigning
the rest of the system. Sensible engineering, suspiciously rare in the wild.

This work has been developed at
[CIRTESU](https://blogs.uji.es/cirtesu/), the Research Centre for Robotics and
Underwater Technologies at Universitat Jaume I.

## Architecture 🧭

For a detailed overview, see the [SURA architecture documentation](https://sura-framework.readthedocs.io/en/latest/).

The workspace is organized into several layers:

- Vehicle bringup and system composition.
- Hardware access and actuator/sensor integration.
- Sensor processing and perception pipelines.
- Localization and vehicle state estimation.
- Navigation and state adaptation for control.
- Teleoperation, diagnostics, and operator tools.
- Shared message definitions.

Each package lives in its own Git repository under `src/`. This meta-repository
only stores the manifest required to recreate a known workspace composition.

## Packages 📦

- [`sura_bringup`](https://github.com/slopezba/sura_bringup): main launch and
  orchestration package. It brings together the hardware interface, sensors,
  localization, navigation, teleoperation, diagnostics, and vehicle-level
  configuration.
- [`sura_hardware_interface`](https://github.com/inesperez03/sura_hardware_interface):
  ROS 2 hardware interface for the vehicle. It is currently focused on Raspberry
  Pi plus Blue Robotics Navigator integration, exposing the hardware needed by
  the control stack and leaving room for additional actuators and sensors.
- [`sura_sensors`](https://github.com/inesperez03/sura_sensors): vehicle sensor
  integration layer. It groups sensor drivers and ROS 2 interfaces that feed the
  rest of the architecture.
- [`sura_cameras`](https://github.com/slopezba/sura_cameras): launch files and
  image-processing pipelines for cameras, visual perception, and related flows.
- [`sura_controllers`](https://github.com/slopezba/sura_controllers): ROS 2
  Control controller plugins shared by the SURA AUV and USV stacks, including
  common thruster allocation, AUV controllers, and USV controllers.
- [`sura_imu`](../sura_imu): IMU processing and attitude-estimation package. It
  is present in this workspace as a local package, but it is not currently a Git
  repository, so it cannot be pinned in `workspace.repos`.
- [`sura_localization`](https://github.com/slopezba/sura_localization):
  localization and sensor-fusion package for estimating the vehicle state from
  the available sensors.
- [`sura_navigator`](https://github.com/slopezba/sura_navigator): navigation
  state adapter between the vehicle state and the controller stack.
- [`sura_teleop`](https://github.com/slopezba/sura_teleop): teleoperation
  package for manual control and operator interaction.
- [`sura_aruco_localization`](https://github.com/sura-framework/sura_aruco_localization): robot
  localization with ArUco markers, for any marker map.
- [`sura_diagnostics`](https://github.com/slopezba/sura_diagnostics):
  diagnostics and observability tools for monitoring the running system.
- [`sura_msgs`](https://github.com/inesperez03/sura_msgs): shared ROS 2 message
  definitions used by the SURA packages.

## Robot Setup 🛠️

The intended onboard setup starts with a Raspberry Pi and a microSD card,
preferably **128 GB**. The card should contain a Raspberry Pi OS/Raspbian-based
system prepared for the robot. Once the board boots, the complete SURA runtime
runs inside Docker on the robot.

From the robot, clone this workspace and install the `sura` command:

```bash
git clone <SURA_WS_META_REPOSITORY_URL> sura_ws_meta
cd sura_ws_meta
./install.sh
```

Start the Docker runtime:

```bash
sura start
```

On the first run, the command asks for:

- Robot name.
- `ROS_DOMAIN_ID`.
- DDS middleware: `CycloneDDS` or `FastDDS`.

The container is started with the workspace mounted at `/sura_ws_meta`, access to
the robot devices, host networking, and host IPC. It does not launch any ROS 2
package automatically.

To open an interactive terminal inside the container, run:

```bash
sura shell
```

To stop and remove the Docker runtime, run:

```bash
sura stop
```

Useful commands:

```bash
sura status
sura logs
sura config
sura reconfigure
sura doctor
```

## ROS 2 Jazzy

This branch runs on ROS 2 Jazzy (Ubuntu 24.04). Main differences with the Humble version:

- The Docker image is built from [`docker/Dockerfile`](docker/Dockerfile) the first time that
  `sura start` runs. It needs Internet and takes a while on a Raspberry Pi.
- Every computer of the robot (Raspberry Pi, Jetson, ground station) has to use Jazzy. ROS 2 does
  not support communication between Humble and Jazzy.
- Delete `build/`, `install/` and `log/` when moving a workspace from Humble.
- Outside the container, set `ROS_AUTOMATIC_DISCOVERY_RANGE=SYSTEM_DEFAULT` when using CycloneDDS.
  Otherwise it only allows 33 processes per computer, SURA starts more, and the last ones stop
  with "Failed to find a free participant index".
- In the `<ros2_control>` block of a robot description, thrusters and lights are `<gpio>` and not
  `<joint>`: Jazzy rejects joints that are fixed or do not exist in the URDF.

## Simulation 🧪

Although SURA is designed to run onboard real robots, the same architecture can
also be used to simulate the robot with the
[Stonefish](https://stonefish.readthedocs.io/) simulator. This makes it possible
to validate launch files, sensor flows, navigation components, and operator
workflows before using physical hardware.

The project is under constant development. Upcoming work is expected to include
simulation support for both the BlueBoat and the BlueROV2.

## Workspace Manifest 🗂️

- [`workspace.repos`](workspace.repos): exact repository manifest for recreating
  the SURA workspace with `vcstool`.
- [`workspace_code_cleaning.repos`](workspace_code_cleaning.repos): the same packages in their
  `code-cleaning` branch, with the robot descriptions.
- [`workspace_jazzy.repos`](workspace_jazzy.repos): the same packages in their `jazzy` branch, made
  from `code-cleaning`. It is the one to use in this branch.
- [`workspace_testing.repos`](workspace_testing.repos): the `testing` branches, with the tests and
  the measurement tools.

## Recreate The Workspace 🔁

From the workspace root:

```bash
mkdir -p src
vcs import src < workspace_jazzy.repos
```

## Build 🔧

Always build from the workspace root:

```bash
colcon build
```

Inside the SURA container this builds in Release, without tests and with two packages at a time,
as written in [`colcon_defaults.yaml`](colcon_defaults.yaml). Outside the container, set it first:

```bash
export COLCON_DEFAULTS_FILE=$PWD/colcon_defaults.yaml
```

## Extending SURA 🚀

The architecture is prepared to grow with new hardware and mission needs.
Additional sensors, actuators, payload controllers, perception modules,
localization sources, or vehicle-specific launch files can be integrated as new
ROS 2 packages or as extensions of the existing packages.

## Update The Manifest 📝

When the repositories reach a known good state, regenerate or edit
`workspace.repos` and commit the change in this repository.

## Citation 📖

If you use SURA in your research, please cite:

```bibtex
@misc{lopezbarajas2026suramodularreconfigurablearchitecture,
  title={SURA: A Modular and Reconfigurable Architecture for Heterogeneous Surface and Underwater Robotic Systems},
  author={Salvador Lopez-Barajas and Ines Perez-Edo and Mario Lopez-Honrubia and Raul Marin Prades and Pedro J. Sanz},
  year={2026},
  eprint={2612.11216},
  archivePrefix={arXiv},
  primaryClass={cs.RO},
  url={https://arxiv.org/abs/2612.11216},
}
```
