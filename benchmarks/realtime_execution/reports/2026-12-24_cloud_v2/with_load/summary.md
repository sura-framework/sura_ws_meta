Mean of the runs ± half width of the 95 % confidence interval.

| Metric | V1-load | V2-load | V2-load-apart | V2-load change | V2-load-apart change |
|---|---|---|---|---|---|
| CPU of all SURA (% of one core) | 52.02 ± 7.2 | 46.32 ± 4.7 | 48.95 ± 6.1 | -11.0 % | -5.9 % |
| CPU of ros2_control_node (% of one core) | 19.18 ± 3 | 14.97 ± 1.5 | 17.36 ± 2.2 | -22.0 % | -9.5 % |
| CPU of the control thread (% of one core) | 1.842 ± 0.38 | 1.598 ± 0.25 | 1.692 ± 0.25 | -13.3 % | -8.1 % |
| CPU used by the computer until the measurement (s) | 41.53 ± 5.1 | 44.16 ± 5.3 | 32.96 ± 5.5 | +6.3 % | -20.6 % |
| Start until the control chain is active (s) | 2.216 ± 0.25 | 2.538 ± 0.14 | 2.376 ± 0.27 | +14.5 % | +7.2 % |
| Processes | 38 ± 0 | 38 ± 0 | 38 ± 0 | +0.0 % | +0.0 % |
| Threads | 509.4 ± 0.68 | 509.8 ± 0.56 | 509.6 ± 0.68 | +0.1 % | +0.0 % |
| Memory (PSS) (MiB) | 417.9 ± 1.3 | 415.7 ± 0.75 | 416.5 ± 1.2 | -0.5 % | -0.3 % |
| Context switches (1/s) | 2.345e+04 ± 2.8e+02 | 2.548e+04 ± 2.1e+02 | 2.538e+04 ± 2.7e+02 | +8.6 % | +8.2 % |
| Core migrations (1/s) | 794.2 ± 19 | 2.776 ± 1.1 | 0.4601 ± 0.34 | -99.7 % | -99.9 % |
| Minor page faults (1/s) | 13.36 ± 0.19 | 12.23 ± 0.52 | 12.36 ± 0.32 | -8.5 % | -7.4 % |
| Time waiting for a core (ms/s) | 4328 ± 6.5e+02 | 3551 ± 5e+02 | 3158 ± 6e+02 | -18.0 % | -27.0 % |
| Cycle execution, median (µs) | 89.5 ± 17 | 78.85 ± 13 | 82.35 ± 12 | -11.9 % | -8.0 % |
| Cycle execution, P99 (µs) | 156.5 ± 44 | 131.4 ± 22 | 153.8 ± 17 | -16.1 % | -1.7 % |
| Cycle execution, P99.9 (µs) | 202.8 ± 60 | 169.1 ± 41 | 212.2 ± 22 | -16.6 % | +4.7 % |
| Cycle execution, maximum observed (µs) | 579.1 ± 5.9e+02 | 357.9 ± 3.1e+02 | 397.8 ± 3.1e+02 | -38.2 % | -31.3 % |
| read(), median (µs) | 5.105 ± 1.4 | 4.048 ± 1.4 | 5.755 ± 0.96 | -20.7 % | +12.7 % |
| update(), median (µs) | 72.09 ± 13 | 65.72 ± 9.9 | 65.72 ± 9.5 | -8.8 % | -8.8 % |
| write(), median (µs) | 6.232 ± 2.1 | 4.512 ± 0.77 | 5.286 ± 0.76 | -27.6 % | -15.2 % |
| Wake-up latency, median (µs) | 15.07 ± 4.7 | 14.97 ± 3.6 | 32.2 ± 9.1 | -0.7 % | +113.6 % |
| Wake-up latency, P99 (µs) | 37.45 ± 11 | 41.29 ± 15 | 86.28 ± 10 | +10.3 % | +130.4 % |
| Wake-up latency, P99.9 (µs) | 558.7 ± 8.6e+02 | 109.6 ± 1.1e+02 | 186.7 ± 1.3e+02 | -80.4 % | -66.6 % |
| Response time, P99 (µs) | 198.6 ± 57 | 161.8 ± 29 | 225.1 ± 23 | -18.5 % | +13.3 % |
| Response time, P99.9 (µs) | 821.1 ± 8.5e+02 | 279.3 ± 1.5e+02 | 369.4 ± 1.4e+02 | -66.0 % | -55.0 % |
| Response time, maximum observed (µs) | 4309 ± 4.9e+03 | 2037 ± 2.2e+03 | 1915 ± 2.1e+03 | -52.7 % | -55.6 % |
| Period, standard deviation (µs) | 74.12 ± 79 | 34.25 ± 43 | 33.16 ± 25 | -53.8 % | -55.3 % |
| Control frequency (Hz) | 200 ± 2.6e-05 | 200 ± 6.3e-05 | 200 ± 0.00017 | +0.0 % | +0.0 % |
| Cycles over 5 ms (%) | 0.005001 ± 0.0085 | 0 ± 0 | 0 ± 0 | -100.0 % | -100.0 % |
| Pose setpoint to thrusters, median (ms) | 2.979 ± 0.63 | 3.698 ± 0.58 | 2.806 ± 0.71 | +24.2 % | -5.8 % |
| Pose setpoint to thrusters, P95 (ms) | 5.854 ± 0.96 | 6.037 ± 1 | 4.967 ± 0.53 | +3.1 % | -15.1 % |
| Command through the arbitrator, median (ms) | 0.4357 ± 0.033 | 0.366 ± 0.028 | 0.3536 ± 0.024 | -16.0 % | -18.8 % |
| Command through the arbitrator, P95 (ms) | 1.345 ± 0.61 | 1.14 ± 1.1 | 1.641 ± 2.2 | -15.2 % | +22.0 % |
| Pressure to navigation, median (ms) | 29.91 ± 4.9 | 23.68 ± 6.6 | 26.54 ± 6.7 | -20.8 % | -11.3 % |
| Pressure to navigation, P95 (ms) | 39.14 ± 6.4 | 35.02 ± 8.3 | 35.25 ± 6.6 | -10.5 % | -9.9 % |
| Pressure to thrusters, median (ms) | 33.43 ± 5.2 | 26.29 ± 5.9 | 29.31 ± 6.7 | -21.4 % | -12.3 % |
| Pressure to thrusters, P95 (ms) | 42.35 ± 6.5 | 38 ± 8 | 37.84 ± 6.4 | -10.3 % | -10.7 % |
| Navigation frequency (Hz) | 50 ± 0.0034 | 50 ± 0.006 | 50 ± 0.0032 | +0.0 % | +0.0 % |
| Thruster command frequency (Hz) | 199.7 ± 0.26 | 199.7 ± 0.31 | 200 ± 0.016 | +0.0 % | +0.2 % |
