cmake_minimum_required(VERSION 3.8)
project(sura_benchmark)

# Always optimised, so that the instrumentation costs the same in every version of SURA.
set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_compile_options(-Wall -Wextra)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(controller_manager_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sura_msgs REQUIRED)

add_library(loop_probe SHARED src/loop_probe.cpp)
ament_target_dependencies(loop_probe rclcpp)
target_link_libraries(loop_probe ${CMAKE_DL_LIBS})

add_executable(workload src/workload.cpp)
ament_target_dependencies(
  workload rclcpp controller_manager_msgs geometry_msgs sensor_msgs std_msgs sura_msgs)

install(TARGETS loop_probe DESTINATION lib/${PROJECT_NAME})
install(TARGETS workload DESTINATION lib/${PROJECT_NAME})

ament_package()
