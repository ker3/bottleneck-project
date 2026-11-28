Measured on `BluePC`, kernel 6.18.58.1-microsoft-standard-WSL2. Each value is the median of the runs listed in its JSON file.

| Scenario | Flow | Predicted (Mbit) | Measured (Mbit) | Ratio | Result | Suspect link |
|---|---|---|---|---|---|---|
| 1-single-h1-h3 | h1→h3 | 100 | 95.4 | 0.95 | PASS | - |
| 2-single-h1-h2 | h1→h2 | 100 | 95.6 | 0.96 | PASS | - |
| 3-fan-in-h1h2-to-h3 | h1→h3 | 50 | 24.6 | 0.49 | FAIL | - |
| 3-fan-in-h1h2-to-h3 | h2→h3 | 50 | 70.6 | 1.41 | PASS | - |
| 4-shared-source-link | h1→h3 | 50 | 47.8 | 0.96 | PASS | - |
| 4-shared-source-link | h1→h2 | 50 | 47.5 | 0.95 | PASS | - |
| 5-fault-degrade | h1→h3 | 100 | 9.6 | 0.10 | FAIL | r1-h3 |
| 6-fault-down | h1→h3 | 100 | 0.0 | 0.00 | FAIL | r1-h3 |
| 7-fault-loss | h1→h3 | 100 | 9.2 | 0.09 | FAIL | r1-h3 |
