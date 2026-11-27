#!/bin/bash
# Removes the lab. Deleting a namespace also deletes its cables, bridge and qdiscs.
# Safe to run on a half-built lab: missing namespaces are skipped.
# Run: sudo ./teardown.sh
for ns in h1 h2 h3 r1; do
  ip netns del "$ns" 2>/dev/null || true
done
pkill -x iperf3 2>/dev/null || true   # stray iperf3 processes from an interrupted run
echo "Lab removed."
