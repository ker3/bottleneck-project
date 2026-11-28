#!/bin/bash

LOG=logs/health.log

echo "Total lines:"
wc -l < "$LOG"

echo "Total ERROR lines:"
grep -c ERROR "$LOG"

echo "Total WARN lines:"
grep -c WARN "$LOG"

echo "First ERROR line:"
grep ERROR "$LOG" | head -1

echo "First WARN line:"
grep WARN "$LOG" | head -1

echo "Saved problem lines (ERROR,WARN):"
grep -v INFO "$LOG" > logs/problems.log
wc -l < logs/problems.log
