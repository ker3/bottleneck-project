# Where's the bottleneck? Rebuilding and expanding on a technical question from my NVIDIA interview

After my 2nd interview I understood I had prepped incorrectly, so I re-educated on networking layer fundamentals and turned the question I was asked into a virtual network I could test and break.

```
 h1 ──100 Mbit──┐
                r1 ──100 Mbit── h3      two lines in, one line out to h3
 h2 ──100 Mbit──┘
```

I predicted the bottlenecks by hand, tested the tool Claude wrote against my predictions, found 4 problems and directed the fixes. I wrote my own check scripts (IPs, speed limits, log summary, system health) and broke the network on purpose to see what got caught.

Additionally, the interview showed a network map, but in a real system the host itself can be the bottleneck, so I added checks for system health. I also searched the network's health log with Linux commands and my own script, and found the bottleneck there.

**Results, measured:**
- h1 + h2 -> h3 at once: up to 200 Mbit of traffic, one 100 Mbit line into h3 -> the line filled up (95.4 of 100) and packets piled up and dropped at r1. That's the interview bottleneck.
- The same bottleneck showed up in the health log: dropped packets on r1-h3 within 2 seconds of h1 and h2 starting to send.
- The tool first called this a failure because TCP split the line unevenly (67.3 / 27.9) - a false alarm I found and directed the fix for.
- Slowed link, cable down, packet loss: all caught, right link named.
- 2% packet loss + 20 ms delay together: 95.3 -> 7.1 Mbit.
- Measured on WSL2; numbers vary a little run to run.

**How to run it** (Linux or WSL2 with iproute2, iperf3, Python 3, pytest, sudo; the packet-loss test needs netem):
1. `sudo ./setup.sh` - build the network
2. `sudo python3 check_ips.py` and `sudo python3 check_rates.py` - checks I wrote: does the network match the design (IPs, speed limits) before measuring anything?
3. `sudo ./scripts/run_benchmarks.sh` - every scenario, about 4 min, results in `results/latest/`
4. `sudo ./scripts/make_incident.sh` - breaks and repairs the network while logging its health, about 2 min
5. `./scripts/summary.sh` - log summary I wrote: when and where did the problems start?
6. `./scripts/system_health.sh` - host check I wrote: is my device the bottleneck?
7. `python3 -m pytest -q` - 35 tests
8. `sudo ./teardown.sh` - remove the network

The virtual network, bottleneck tool, and the monitoring and fault-injection scripts were built with Claude. However, the fixes I directed, predictions, testing, and the scripts marked "I wrote" are mine.
Full notes: [KEREN_NOTES.md](KEREN_NOTES.md)
