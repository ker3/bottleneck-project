#!/bin/bash
# Return the lab to its original state by rebuilding it from scratch.
set -e
cd "$(dirname "$0")"
./teardown.sh
./setup.sh
