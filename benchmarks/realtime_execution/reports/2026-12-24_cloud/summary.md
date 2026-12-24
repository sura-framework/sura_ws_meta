Mean of the runs ± half width of the 95 % confidence interval.

| Metric | V0 | V0-Release | V1 | V0-Release change | V1 change |
|---|---|---|---|---|---|
| CPU of all SURA (% of one core) | 58.82 ± 4.2 | 47.06 ± 5.9 | 39.2 ± 3.2 | -20.0 % | -33.4 % |
| CPU of ros2_control_node (% of one core) | 25.95 ± 1.4 | 18.09 ± 1.9 | 12.3 ± 0.81 | -30.3 % | -52.6 % |
| CPU of the control thread (% of one core) | 7.586 ± 0.67 | 5.577 ± 0.88 | 1.427 ± 0.11 | -26.5 % | -81.2 % |
| CPU used by the computer until the measurement (s) | 33.98 ± 15 | 30.96 ± 13 | 20.14 ± 16 | -8.9 % | -40.7 % |
| Start until the control chain is active (s) | 4.881 ± 0.13 | 4.722 ± 0.36 | 2.095 ± 0.14 | -3.3 % | -57.1 % |
| Processes | 38 ± 0 | 38 ± 0 | 38 ± 0 | +0.0 % | +0.0 % |
| Threads | 500 ± 0 | 500 ± 0 | 509.6 ± 0.68 | +0.0 % | +1.9 % |
| Memory (PSS) (MiB) | 491.2 ± 5.2 | 458.4 ± 8.1 | 410.6 ± 3.8 | -6.7 % | -16.4 % |
| Context switches (1/s) | 2.582e+04 ± 2.1e+03 | 2.44e+04 ± 2.5e+03 | 1.992e+04 ± 1e+03 | -5.5 % | -22.8 % |
| Core migrations (1/s) | 8999 ± 2e+03 | 8742 ± 2.4e+03 | 5770 ± 6.8e+02 | -2.9 % | -35.9 % |
| Minor page faults (1/s) | 14.25 ± 0.55 | 14.29 ± 0.27 | 13.68 ± 0.23 | +0.3 % | -4.0 % |
| Time waiting for a core (ms/s) | 1353 ± 3e+02 | 1288 ± 1.1e+02 | 1098 ± 1.5e+02 | -4.8 % | -18.9 % |
| Cycle execution, median (µs) | 282.6 ± 29 | 197.6 ± 23 | 69.5 ± 5 | -30.1 % | -75.4 % |
| Cycle execution, P99 (µs) | 873 ± 1.1e+02 | 753.2 ± 1.9e+02 | 113.9 ± 13 | -13.7 % | -86.9 % |
| Cycle execution, P99.9 (µs) | 1007 ± 1.3e+02 | 885.2 ± 2e+02 | 132.5 ± 13 | -12.1 % | -86.8 % |
| Cycle execution, maximum observed (µs) | 1140 ± 1.4e+02 | 1127 ± 2.9e+02 | 172.6 ± 31 | -1.1 % | -84.9 % |
| read(), median (µs) | 18.66 ± 2.5 | 4.851 ± 0.82 | 3.598 ± 0.39 | -74.0 % | -80.7 % |
| update(), median (µs) | 202.7 ± 20 | 160.8 ± 27 | 56.79 ± 4 | -20.7 % | -72.0 % |
| write(), median (µs) | 43.85 ± 3.2 | 23.54 ± 1.6 | 4.18 ± 0.4 | -46.3 % | -90.5 % |
| Wake-up latency, median (µs) | 16.99 ± 2.5 | 14.48 ± 1 | 15.98 ± 1.8 | -14.8 % | -5.9 % |
| Wake-up latency, P99 (µs) | 76.76 ± 57 | 134.8 ± 94 | 94.49 ± 1e+02 | +75.6 % | +23.1 % |
| Wake-up latency, P99.9 (µs) | 117.5 ± 69 | 197.8 ± 1.2e+02 | 129.2 ± 1.2e+02 | +68.4 % | +10.0 % |
| Response time, P99 (µs) | 900.7 ± 1.1e+02 | 776.5 ± 1.9e+02 | 190.7 ± 90 | -13.8 % | -78.8 % |
| Response time, P99.9 (µs) | 1054 ± 1.1e+02 | 916.5 ± 2e+02 | 234.9 ± 1.1e+02 | -13.0 % | -77.7 % |
| Response time, maximum observed (µs) | 1263 ± 80 | 1318 ± 5.1e+02 | 476 ± 4e+02 | +4.4 % | -62.3 % |
| Period, standard deviation (µs) | 19.44 ± 8.7 | 32.98 ± 27 | 25.55 ± 32 | +69.7 % | +31.4 % |
| Control frequency (Hz) | 200 ± 7.6e-05 | 200 ± 0.00024 | 200 ± 3.4e-05 | +0.0 % | +0.0 % |
| Cycles over 5 ms (%) | 0 ± 0 | 0 ± 0 | 0 ± 0 | +nan % | +nan % |
| Pose setpoint to thrusters, median (ms) | 17.77 ± 0.73 | 17.73 ± 0.28 | 2.556 ± 0.64 | -0.3 % | -85.6 % |
| Pose setpoint to thrusters, P95 (ms) | 20.28 ± 0.2 | 20.12 ± 0.27 | 4.765 ± 0.23 | -0.8 % | -76.5 % |
| Command through the arbitrator, median (ms) | 75.2 ± 11 | 70 ± 8.5 | 0.4906 ± 0.01 | -6.9 % | -99.3 % |
| Command through the arbitrator, P95 (ms) | 173.5 ± 36 | 188.6 ± 9.9 | 0.5935 ± 0.053 | +8.7 % | -99.7 % |
| Pressure to navigation, median (ms) | 29.33 ± 10 | 29.13 ± 6.2 | 25.56 ± 8.5 | -0.7 % | -12.9 % |
| Pressure to navigation, P95 (ms) | 38.05 ± 10 | 37.95 ± 7.5 | 35 ± 10 | -0.3 % | -8.0 % |
| Pressure to thrusters, median (ms) | 41.79 ± 11 | 42.86 ± 6.9 | 28.58 ± 8.4 | +2.6 % | -31.6 % |
| Pressure to thrusters, P95 (ms) | 50.63 ± 11 | 51.61 ± 8.1 | 38.01 ± 10 | +1.9 % | -24.9 % |
| Navigation frequency (Hz) | 50 ± 0.00012 | 50 ± 0.0002 | 50 ± 0.0012 | +0.0 % | +0.0 % |
| Thruster command frequency (Hz) | 200 ± 0.0014 | 200 ± 0.00088 | 200 ± 0.0011 | +0.0 % | +0.0 % |
