# Detailed notes

After my 2nd interview, I understood that I had prepped incorrectly for it, so I re-educated: fundamentals of networking layers RATHER than just the physical layer; Grokking Algorithms RATHER than just practicing Linux commands and Python scripts.

I ping ponged ideas with Claude to build a virtual network based on the layer fundamentals and the bottleneck question from the interview. Claude wrote the lab and the tool; I tested them against my own predictions, found 4 problems and directed the fixes.

The interview showed a network map. But in a real system you also need to check that the network matches its design, look through the logs, and make sure the host itself isn't the bottleneck. So I used the Linux commands I'd practiced before the interview and wrote my own scripts to check IPs and speed limits, search the health log, and check the host.

## Diagram
```
 h1 10.0.1.10 ──100 Mbit──┐
                          r1 ──100 Mbit── h3 10.0.2.10
 h2 10.0.1.20 ──100 Mbit──┘
 
 Inside r1:
   br0 (switch)  10.0.1.1   ← ports r1-h1, r1-h2 (no IP)   gateway for h1, h2
   r1-h3         10.0.2.1                                   gateway for h3
```
Claude had given diff bandwidths/speeds but I changed that to present the problem as I understood it from the interview (no spines and leaves though).
## My predictions vs. the tool
| Example         | My path            | My bottleneck   | My rate  | Tool says               | Match?                    | Notes |
|-----------------|--------------------|-----------------|----------|-------------------------|---------------------------|-------|
| h1->h3          | h1-r1-h3           | None            | 100      | 100, h1-r1              | Rate: yes Bottleneck: no  | K was right, tool was wrong. Will need to implement changes. |
| h1->h2          | h1-h2              | None            | 100      | 100, h1-r1              | Rate: yes Bottleneck: no  | K was right, tool was wrong. h1 and h2 are on the same network, so no need for router. Will need to change. |
| h3->h1          | h3-r1-h1           | None            | 100      | 100, r1-h3              | Rate: yes Bottleneck: no  | K was right, tool was wrong. Also the tool writes r1-h3 even though the traffic goes from h3 to r1. Will need to change. |
| h1->h3 + h2->h3 | h1-r1-h3, h2-r1-h3 | Going out to h3 | 50 each  | 50 each, r1-h3          | Rate: yes Bottleneck: yes | Both right. Like in the interview: two lines go into the router but only one line goes out to h3, so only half can get through. |
| h1->h3 + h1->h2 | h1-r1-h3, h1-h2    | None            | 100 each | 50 each, h1-r1          | Rate: no Bottleneck: no   | Tool was right, K was wrong. Both flows have to leave h1 through its one line, so they share it. |
| h1->h3 + h3->h1 | h1-r1-h3, h3-r1-h1 | None            | 100 each | 100 each, h1-r1 / r1-h3 | Rate: yes Bottleneck: no  | K was right, tool was wrong. Opposite directions don't compete. Will need to change. |

## Does the "Real" (Virtual) network match the diagram?
 
### IP addresses
```
for ns in h1 h2 h3 r1; do echo "== $ns"; sudo ip netns exec $ns ip -br a; done
== h1
lo               UNKNOWN        127.0.0.1/8 ::1/128
h1-eth0@if27     UP             10.0.1.10/24 fe80::cc86:2ff:fe1f:8629/64
== h2
lo               UNKNOWN        127.0.0.1/8 ::1/128
h2-eth0@if29     UP             10.0.1.20/24 fe80::8cdc:1aff:fe45:5992/64
== h3
lo               UNKNOWN        127.0.0.1/8 ::1/128
h3-eth0@if31     UP             10.0.2.10/24 fe80::186f:c9ff:fe8e:c43b/64
== r1
lo               UNKNOWN        127.0.0.1/8 ::1/128
br0              UP             10.0.1.1/24 fe80::40ab:79ff:febb:fee/64
r1-h1@if28       UP             fe80::782f:9cff:feff:2ec2/64
r1-h2@if30       UP             fe80::40ab:79ff:febb:fee/64
r1-h3@if32       UP             10.0.2.1/24 fe80::2c71:fff:fe24:1319/64
```
All 5 IPs match. All interfaces are up. r1-h1 and r1-h2 have no IPv4 - they're switch ports. Subnet gateway IP is in br0.
 
### Routing tables
```
for ns in h1 h2 h3; do echo "== $ns"; sudo ip netns exec $ns ip route; done
== h1
default via 10.0.1.1 dev h1-eth0
10.0.1.0/24 dev h1-eth0 proto kernel scope link src 10.0.1.10
== h2
default via 10.0.1.1 dev h2-eth0
10.0.1.0/24 dev h2-eth0 proto kernel scope link src 10.0.1.20
== h3
default via 10.0.2.1 dev h3-eth0
10.0.2.0/24 dev h3-eth0 proto kernel scope link src 10.0.2.10
```
The routing tables show the travel paths between hosts - how they hop.
 
### Real routing decisions (from h1)
My prediction: to send to 10.0.2.10 it will go via 10.0.1.1. To send to 10.0.1.20 it will not.
```
sudo ip netns exec h1 ip route get 10.0.2.10
10.0.2.10 via 10.0.1.1 dev h1-eth0 src 10.0.1.10 uid 0
sudo ip netns exec h1 ip route get 10.0.1.20
10.0.1.20 dev h1-eth0 src 10.0.1.10 uid 0
```
If they're on the same network, they have no need to go via the router.
 
## My own script: check_ips.py - does the network match the design?
All match, but why don't I use a script to confirm that they match rather than manual search. *To run a Linux command from Py and get output text: import subprocess*
 
```
sudo python3 check_ips.py
PASS h1 h1-eth0 10.0.1.10
PASS h2 h2-eth0 10.0.1.20
PASS h3 h3-eth0 10.0.2.10
PASS r1 br0 10.0.1.1
PASS r1 r1-h3 10.0.2.1
```
 
Bugs I found in my script:
1. It wasn't parsed right.
2. It was showing less passes but not showing fails.
 
We can virtually delete the cable between the router and h3:
```
sudo ip netns exec r1 ip link del r1-h3
sudo python3 check_ips.py
PASS h1 h1-eth0 10.0.1.10
PASS h2 h2-eth0 10.0.1.20
FAIL h3 h3-eth0 not found!
PASS r1 br0 10.0.1.1
FAIL r1 r1-h3 not found!
```
 
Wrong IP address:
```
sudo ip netns exec h2 ip addr del 10.0.1.20/24 dev h2-eth0
sudo ip netns exec h2 ip addr add 10.0.1.99/24 dev h2-eth0
sudo python3 check_ips.py
PASS h1 h1-eth0 10.0.1.10
FAIL h2 h2-eth0 expected 10.0.1.20 got 10.0.1.99
PASS h3 h3-eth0 10.0.2.10
PASS r1 br0 10.0.1.1
PASS r1 r1-h3 10.0.2.1
```

## Benchmark test
### What I ran
```
sudo ./scripts/run_benchmarks.sh
```
In designing this, I ping ponged ideas with claude for different scenarios to test.
Running the tool on every scenario at once to get measured numbers: A- does the reality match the predictions? B- does the tool catch faults?
Each scenario's results are saved separately, plus one combined table (RESULTS.md).
Tolerance can be set to determine pass/fail. Claude's bottleneck.py uses 0.85. What would it be in a real scenario, and what decides that?

Output: results/1st run (before the fixes), results/Post-patch (after), and new runs go to results/latest.

### First run: what I found
Notes: bottleneck name still has to be changed- something I flagged in initial round of tests.

- Scenario 1, 2—great. 1: h1->h3 via router. 2: h1->h2 on same subnet, no router needed. HOWEVER for 2 it still shows the path through r1 so that needs to be fixed to say that it was via the switch.
- Scenario 3: 18 packets were dropped at r1 port to h3. Bottleneck caught at r1 on the single line into h3. HOWEVER: the tool said fail even though nothing was broken. The line into h3 was full, but h1 and h2 didn't split it evenly (h2 got 70.6 vs predicted 50). False alarm- code needs to judge the shared line rather than each flow.
- Scenario 4: fine but by luck- one run did split unevenly and could have flagged the same false alarm from scenario 3.
- Scenario 5: intentional degrade from 100 to 10Mbit. Tool caught the fault, the link, reported the problem.
- 6: cable down intentionally. No data made it, r1->h3 was reported, reported iperf3 error, reported link state!
- 7: intentional packet loss- line from r1 to h3 loses 2% of packets and delays each by 20 ms to simulate a bad cable or link. (I learned: Linux netem). Here it spotted netem but in real testing we'd have error counters.

### Fixes I decided on
- bottleneck name: when all links on a flow's path are equal -> tool should print None (all equal)
- Path for hosts on same subnet (scenario 2): need for paths via router to say whether it was switch (same subnet) or out the router for diff network.
- should show direction of traffic (if h3 -> h1, that's what it should show)
- judge shared line (total) instead of each flow -> fix scenario 3's false alarm

### Second run, after the fixes
Patch written by claude  based on my fixes -> now we'll test. Results from first run were put into a folder whose name corresponds, new results put into a folder called Post-patch so that the original reports wouldn't be erased in a rewrite.

RESULTS:
- Scenario 3 splits unevenly but gets called out for it and says it's not a fault-> pass. The line into h3 was full (95.4 of 100).
- All 35 tests pass.
- Bottleneck names fixed: "none (all equal)" when links are equal, and direction shown (r1->h3).
- h1->h2 now shows it goes through the switch, not the router.
- Faults (scenarios 5, 6, 7) still caught, with r1-h3 named.


## Next: check_rates.py - every link should really be 100 Mbit
The bottleneck depends on the link speeds, so I wanted a check that each one is what the design says.
I'll use similar structure to my Ips script so I'll duplicate the file and rename. Learned: cp command in Linux.
```
cp check_ips.py check_rates.py
```
And I'll verify it's there by using ls, then edit with nano.
Changes: expected table should have 6 rows for each cable end and 100Mbit, change Linux command—learned tc; enumerate the words and find "rate" then take the word after it…

## Run script
```
sudo python3 check_rates.py
```
Results:
```
keren@BluePC:~/Linux_Practice/bottleneck-project$ sudo python3 check_rates.py
PASS h1 h1-eth0 100Mbit
PASS h2 h2-eth0 100Mbit
PASS h3 h3-eth0 100Mbit
PASS r1 r1-h1 100Mbit
PASS r1 r1-h3 100Mbit
PASS r1 r1-h2 100Mbit
```

## Now I need to prove it will catch the problems in our intentional scenarios!
- Slow the r1-h3 limit to 10Mbit
- loss with 2% packet loss
And clear that after so that we're at status quo.
PREDICTIONS:
- Degrade: expect script to catch it
- Loss: no because the loss doesn't change the speed
```
sudo ./inject_fault.sh degrade
sudo python3 check_rates.py
sudo ./clear_fault.sh

sudo ./inject_fault.sh loss
sudo python3 check_rates.py
sudo ./clear_fault.sh
```

Results:
```
PASS h1 h1-eth0 100Mbit
PASS h2 h2-eth0 100Mbit
PASS h3 h3-eth0 100Mbit
PASS r1 r1-h1 100Mbit
PASS r1 r1-h3 100Mbit
PASS r1 r1-h2 100Mbit
Injected 'degrade' on r1/r1-h3
PASS h1 h1-eth0 100Mbit
PASS h2 h2-eth0 100Mbit
PASS h3 h3-eth0 100Mbit
PASS r1 r1-h1 100Mbit
FAIL r1 r1-h3 expected 100Mbit got 10Mbit
PASS r1 r1-h2 100Mbit
Lab removed.
Lab is up.
Injected 'loss' on r1/r1-h3
PASS h1 h1-eth0 100Mbit
PASS h2 h2-eth0 100Mbit
PASS h3 h3-eth0 100Mbit
PASS r1 r1-h1 100Mbit
PASS r1 r1-h3 100Mbit
PASS r1 r1-h2 100Mbit
Lab removed.
Lab is up.
```
## Finding the bottleneck in a log
A real system doesn't come with a map. Can I find the same bottleneck from a health log?
```
sudo ./scripts/make_incident.sh
2026-11-28 17:54:21  1. healthy, no traffic
2026-11-28 17:54:31  2. fan-in: h1 + h2 -> h3
2026-11-28 17:54:46     fan-in over
2026-11-28 17:54:51  3. r1-h3 slowed to 10 Mbit, h1 -> h3
2026-11-28 17:55:08     slowdown removed (lab rebuilt)
2026-11-28 17:55:13  4. packet loss on r1-h3, h1 -> h3
2026-11-28 17:55:29     loss removed (lab rebuilt)
2026-11-28 17:55:34  5. cable r1-h3 down
2026-11-28 17:55:45  6. repaired, healthy
2026-11-28 17:55:55  done: log is in logs/health.log (504 lines)
```
 
### 3 tasks: count lines in the log, count error lines, warn lines
wc -l , grep -c ERROR, grep -c WARN
 
RESULTS: 504 lines, 22 ERROR, 25 WARN
 
22 ERROR lines makes sense-> cable was down 11 seconds * 2 interfaces (r1-h3 + h3-eth0) = 22.
 
### Next: show the first error and warn lines, save the problem lines = anything without the word INFO
```
grep ERROR logs/health.log | head -1
grep WARN logs/health.log | head -1
```
First ERROR: 17:55:35 h3-eth0 state=down -> cable r1-h3 down at 17:55:34 and caught in 1s
 
First WARN: 17:54:32 r1-h3 dropped a packet and is the bottleneck from the interview: 2 senders via one line into h3, so overflow at r1.
 
(I knew because I matched the time in each log line to the timeline the incident script printed)
 
```
grep -v INFO logs/health.log > logs/problems.log
```
However- received a permission error. LEARNED A NEW COMMAND: chown=change owner
```
sudo chown -R keren:keren logs
grep -v INFO logs/health.log > logs/problems.log
```
And checked that I had all lines as expected by doing line count (wc -l) 47 lines expected and confirmed
 
## Next: write summary.sh in scripts and then run it
I'll do nano scripts/summary.sh to create and edit
```
#!/bin/bash
 
LOG=logs/health.log
 
echo "Total lines:"
wc -l < "$LOG"
 
echo "ERROR lines:"
grep -c ERROR "$LOG"
 
echo "WARN lines:"
grep -c WARN "$LOG"
 
echo "First ERROR:"
grep ERROR "$LOG" | head -1
 
echo "First WARN:"
grep WARN "$LOG" | head -1
 
echo "Saved problem lines:"
grep -v INFO "$LOG" > logs/problems.log
wc -l < logs/problems.log
```
To run, recall newly learned chmod +x to make the script runnable the first time.
```
./scripts/summary.sh
Total lines:
504
Total ERROR lines:
22
Total WARN lines:
25
First ERROR line:
2026-11-28 17:55:35 ERROR ns=h3 if=h3-eth0 state=down drops=0 new_drops=0
First WARN line:
2026-11-28 17:54:32 WARN  ns=r1 if=r1-h3 state=up drops=1 new_drops=1
Saved problem lines (ERROR,WARN):
47
```
Same numbers as when I did it by hand.

## Update: making it rerunnable
Claude ran everything in README order as a check and found 3 problems:
- setup.sh failed if run twice ("File exists") -> now cleans up first.
- The incident rebuilt the whole lab between steps, and the monitor sometimes caught the rebuild as false ERRORs -> now each fault is repaired in place.
- Rerunning the benchmark mixed new files with my saved runs -> new runs go to results/latest.
Fixes written by Claude. I reran everything in README order on my machine: all passed.

New incident run (the log now in the repo): 492 lines, 18 ERROR, 25 WARN.
First ERROR: 00:04:00 h3-eth0 down -> cable down at 00:03:59, caught in 1s.
First WARN: 00:02:59 r1-h3 dropped packets -> h1 + h2 started sending at 00:02:57.
 
## Is the host the bottleneck? (system_health.sh)
When the network looks fine, the tool says 'look outside the spec: CPU, host load', so I wrote a script to check the host with the commands I practiced.
```
#!/bin/bash
 
echo "CPU load:"
uptime
 
echo "Number of CPU cores:"
nproc
 
echo "Memory usage:"
free -h
 
echo "Disk space:"
df -h .
 
echo "Logs folder size:"
du -sh logs/
 
echo "Running iperf3 processes:"
ps aux | grep iperf3 | grep -v grep || echo "NONE"
 
echo "Top processes:"
top -b -n 1 | head -12
```
Made it runnable with chmod +x, then ran it.
 
Baseline (nothing running): load 0.00 on 10 cores, 549Mi of 7.5Gi memory used, disk 1% used, logs folder 44K, no iperf3 running. top showed 1 stopped process.
 
If I wanted, I could pipe certain findings out with grep and > into a new file. I could also terminate processes based on their IDs, etc.
