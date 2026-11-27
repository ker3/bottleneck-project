#!/bin/bash
# Return the lab to its known-good state by rebuilding it from scratch.
# A full rebuild takes about a second and can't miss a leftover change.
set -e
cd "$(dirname "$0")"
./teardown.sh
./setup.sh
