#!/usr/bin/env bash
# Copyright 2026 Universitat Jaume I - IRSLab / CIRTESU
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

set -e

echo "============================================================"
echo " Starting SURA"
echo "============================================================"
echo " Robot name        : ${SURA_ROBOT_NAME}"
echo " Robot namespace   : ${SURA_ROBOT_NAMESPACE}"
echo " ROS_DOMAIN_ID     : ${ROS_DOMAIN_ID}"
echo " DDS middleware    : ${SURA_DDS}"
echo " RMW implementation: ${RMW_IMPLEMENTATION}"
echo " Workspace         : /sura_ws_meta"
echo "============================================================"
echo

source /opt/ros/humble/setup.bash

if [ -f /sura_ws_meta/install/setup.bash ]; then
  source /sura_ws_meta/install/setup.bash
fi

exec ros2 launch sura_bringup sura_bringup.launch.py \
  robot_namespace:="${SURA_ROBOT_NAMESPACE}"
