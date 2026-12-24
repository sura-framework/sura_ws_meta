Mean of the runs ± half width of the 95 % confidence interval.

| Metric | base | fifo | fifo-deadline | fifo change | fifo-deadline change |
|---|---|---|---|---|---|
| CPU of all SURA (% of one core) | 37.02 ± 3 | 42.23 ± 7.4 | 42.18 ± 8.5 | +14.1 % | +13.9 % |
| CPU of ros2_control_node (% of one core) | 12.34 ± 1.3 | 14.91 ± 3 | 14.94 ± 3 | +20.8 % | +21.1 % |
| CPU of the control thread (% of one core) | 1.543 ± 0.26 | 2.378 ± 0.43 | 2.655 ± 0.46 | +54.1 % | +72.0 % |
| CPU used by the computer until the measurement (s) | 45.95 ± 4.4 | 42.49 ± 6.7 | 41.68 ± 4 | -7.5 % | -9.3 % |
| Start until the control chain is active (s) | 2.661 ± 0.11 | 2.74 ± 0.14 | 2.621 ± 0.25 | +3.0 % | -1.5 % |
| Processes | 16 ± 0 | 16 ± 0 | 16 ± 0 | +0.0 % | +0.0 % |
| Threads | 254 ± 0 | 254 ± 0 | 254 ± 0 | +0.0 % | +0.0 % |
| Memory (PSS) (MiB) | 226.9 ± 0.3 | 227.2 ± 0.58 | 227.2 ± 0.48 | +0.1 % | +0.1 % |
| Context switches (1/s) | 1.006e+04 ± 5.2e+02 | 8537 ± 81 | 8520 ± 70 | -15.1 % | -15.3 % |
| Core migrations (1/s) | 276.3 ± 47 | 1570 ± 1.5e+02 | 2085 ± 97 | +468.2 % | +654.7 % |
| Minor page faults (1/s) | 2.51 ± 0.084 | 2.476 ± 0.063 | 2.495 ± 0.06 | -1.4 % | -0.6 % |
| Time waiting for a core (ms/s) | 1520 ± 2.2e+02 | 788.2 ± 2.1e+02 | 1049 ± 2.3e+02 | -48.1 % | -31.0 % |
| Cycle execution, median (µs) | 75.5 ± 12 | 115.8 ± 15 | 127.3 ± 16 | +53.4 % | +68.6 % |
| Cycle execution, P99 (µs) | 130.5 ± 25 | 213.8 ± 1.2e+02 | 256.1 ± 1.1e+02 | +63.9 % | +96.3 % |
| Cycle execution, P99.9 (µs) | 191 ± 52 | 321.2 ± 2.1e+02 | 519.6 ± 2.6e+02 | +68.2 % | +172.1 % |
| Cycle execution, maximum observed (µs) | 509.7 ± 3.9e+02 | 974.4 ± 1.7e+03 | 1296 ± 7.2e+02 | +91.2 % | +154.3 % |
| read(), median (µs) | 6.208 ± 0.65 | 6.522 ± 0.94 | 7.194 ± 0.96 | +5.0 % | +15.9 % |
| update(), median (µs) | 55.85 ± 9.3 | 92.95 ± 12 | 101.4 ± 13 | +66.4 % | +81.5 % |
| write(), median (µs) | 7.391 ± 5.4 | 8.818 ± 2.7 | 11.24 ± 1.3 | +19.3 % | +52.1 % |
| Wake-up latency, median (µs) | 28.34 ± 8.7 | 25.8 ± 6.1 | 1206 ± 8.6e+02 | -8.9 % | +4154.7 % |
| Wake-up latency, P99 (µs) | 96.93 ± 44 | 91.03 ± 55 | 2552 ± 8e+02 | -6.1 % | +2533.1 % |
| Wake-up latency, P99.9 (µs) | 902.3 ± 9.5e+02 | 396.6 ± 6.3e+02 | 3806 ± 2.3e+03 | -56.1 % | +321.9 % |
| Response time, P99 (µs) | 201.5 ± 38 | 276.1 ± 1.5e+02 | 2714 ± 8e+02 | +37.1 % | +1247.3 % |
| Response time, P99.9 (µs) | 1029 ± 9.5e+02 | 604.2 ± 6.5e+02 | 4021 ± 2.3e+03 | -41.3 % | +290.8 % |
| Response time, maximum observed (µs) | 1.131e+04 ± 1.6e+04 | 4451 ± 4.2e+03 | 1.148e+04 ± 1.1e+04 | -60.7 % | +1.4 % |
| Period, standard deviation (µs) | 180.9 ± 2.4e+02 | 86.14 ± 81 | 299.1 ± 3.9e+02 | -52.4 % | +65.4 % |
| Control frequency (Hz) | 200 ± 0.00027 | 200 ± 0.00012 | 200 ± 0.011 | -0.0 % | -0.0 % |
| Cycles over 5 ms (%) | 0.01251 ± 0.011 | 0.01001 ± 0.02 | 0.1078 ± 0.17 | -20.0 % | +762.1 % |
| Pose setpoint to thrusters, median (ms) | 3.212 ± 0.8 | 3.082 ± 0.79 | 2.747 ± 0.76 | -4.0 % | -14.5 % |
| Pose setpoint to thrusters, P95 (ms) | 5.688 ± 0.47 | 5.022 ± 0.35 | 5.22 ± 0.58 | -11.7 % | -8.2 % |
| Command through the arbitrator, median (ms) | 0.4452 ± 0.06 | 0.4714 ± 0.059 | 0.4567 ± 0.075 | +5.9 % | +2.6 % |
| Command through the arbitrator, P95 (ms) | 1.262 ± 0.65 | 0.647 ± 0.2 | 0.6569 ± 0.16 | -48.8 % | -48.0 % |
| Pressure to navigation, median (ms) | 26.92 ± 14 | 26.43 ± 7.4 | 25.23 ± 6.8 | -1.8 % | -6.3 % |
| Pressure to navigation, P95 (ms) | 36.21 ± 11 | 34.75 ± 7.1 | 36.36 ± 9.2 | -4.0 % | +0.4 % |
| Pressure to thrusters, median (ms) | 30.24 ± 14 | 30.16 ± 7.6 | 28.3 ± 5.4 | -0.3 % | -6.4 % |
| Pressure to thrusters, P95 (ms) | 39.28 ± 13 | 38.77 ± 6.8 | 39.21 ± 7.5 | -1.3 % | -0.2 % |
| Navigation frequency (Hz) | 49.99 ± 0.028 | 50 ± 0.00022 | 50 ± 0.014 | +0.0 % | +0.0 % |
| Thruster command frequency (Hz) | 199.6 ± 0.26 | 200 ± 0.07 | 199.8 ± 0.35 | +0.2 % | +0.1 % |
