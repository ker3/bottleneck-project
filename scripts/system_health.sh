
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
