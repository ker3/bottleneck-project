Measured on `BluePC`, kernel 6.18.58.1-microsoft-standard-WSL2. Each value is the median of the runs listed in its JSON file.

| Scenario | Flow | Predicted bottleneck | Predicted (Mbit) | Measured (Mbit) | Ratio | Result | Suspect link |
|---|---|---|---|---|---|---|---|
| 1-single-h1-h3 | h1→h3 | none (equal links) | 100 | 95.3 | 0.95 | PASS | - |
| 2-single-h1-h2 | h1→h2 | none (equal links) | 100 | 95.3 | 0.95 | PASS | - |
| 3-fan-in-h1h2-to-h3 | h1→h3 | r1->h3 | 50 | 67.3 | 1.35 | PASS | - |
| 3-fan-in-h1h2-to-h3 | h2→h3 | r1->h3 | 50 | 27.9 | 0.56 | PASS | - |
| 4-shared-source-link | h1→h3 | h1->r1 | 50 | 46.9 | 0.94 | PASS | - |
| 4-shared-source-link | h1→h2 | h1->r1 | 50 | 48.3 | 0.97 | PASS | - |
| 5-fault-degrade | h1→h3 | none (equal links) | 100 | 9.6 | 0.10 | FAIL | r1-h3 |
| 6-fault-down | h1→h3 | none (equal links) | 100 | 0.0 | 0.00 | FAIL | r1-h3 |
| 7-fault-loss | h1→h3 | none (equal links) | 100 | 7.1 | 0.07 | FAIL | r1-h3 |
