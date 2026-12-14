#!/usr/bin/env bash
# Run a command under a 2 GiB memory cap (cgroup) so it can never exhaust system RAM.
exec systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 -- "$@"
