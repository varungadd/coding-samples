#!/usr/bin/env python3
#
# disk_stats_test.py
#
# Checks that a given disk device is visible to the OS and that
# I/O activity causes its stats to update.  Reimplements the
# logic in disk_stats_test.sh using only the Python 3 standard library.
#
# Usage:
#   sudo python3 disk_stats_test.py [device]
#
#   device  short name such as 'sda' or 'nvme0n1' (default: sda)
#           /dev/ prefix is accepted but not required
#
# The script must run as root because hdparm -t needs raw device access.
#
# Exit codes:  0 = PASS,  non-zero = FAIL
#
# Copyright (c) 2024  Varun Gadi
# License: GNU GPL v3

import os
import subprocess
import sys
import time


SETTLE_TIME = 5       # seconds to wait after I/O before re-reading stats
NVDIMM_TAG  = "pmem"  # NVDIMM devices are skipped entirely


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def assert_check(ok, msg, *detail):
    if not ok:
        for line in detail:
            print("  " + line)
        die(msg)


def in_proc_partitions(disk):
    with open("/proc/partitions") as f:
        tokens = f.read().split()
    assert_check(disk in tokens, disk + " not found in /proc/partitions")
    print("  [OK] found in /proc/partitions")


def in_proc_diskstats(disk):
    found = False
    with open("/proc/diskstats") as f:
        for line in f:
            cols = line.split()
            if len(cols) >= 3 and cols[2] == disk:
                found = True
                break
    assert_check(found, disk + " not found in /proc/diskstats")
    print("  [OK] found in /proc/diskstats")


def in_sys_block(disk):
    entries = os.listdir("/sys/block")
    assert_check(
        any(disk in e for e in entries),
        disk + " not found in /sys/block",
    )
    print("  [OK] found in /sys/block")


def stat_file_nonempty(disk):
    path = "/sys/block/" + disk + "/stat"
    assert_check(os.path.isfile(path), path + " does not exist")
    assert_check(os.path.getsize(path) > 0, path + " is empty")
    print("  [OK] " + path + " exists and has content")


def read_diskstats_line(disk):
    with open("/proc/diskstats") as f:
        for line in f:
            cols = line.split()
            if len(cols) >= 3 and cols[2] == disk:
                return line.strip()
    return ""


def read_sys_stat(disk):
    with open("/sys/block/" + disk + "/stat") as f:
        return f.read().strip()


def run_hdparm(disk):
    print("  Running hdparm -t on /dev/" + disk + " ...")
    r = subprocess.run(
        ["hdparm", "-t", "/dev/" + disk],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if r.returncode != 0:
        print("  WARNING: hdparm exited " + str(r.returncode))


def stats_changed(disk):
    proc_before = read_diskstats_line(disk)
    sys_before  = read_sys_stat(disk)

    run_hdparm(disk)

    print("  Waiting " + str(SETTLE_TIME) + "s for stats to settle ...")
    time.sleep(SETTLE_TIME)

    proc_after = read_diskstats_line(disk)
    sys_after  = read_sys_stat(disk)

    assert_check(
        proc_before != proc_after,
        "/proc/diskstats did not change for " + disk,
        "before: " + proc_before,
        "after:  " + proc_after,
    )
    print("  [OK] /proc/diskstats updated")

    assert_check(
        sys_before != sys_after,
        "/sys/block/" + disk + "/stat did not change",
        "before: " + sys_before,
        "after:  " + sys_after,
    )
    print("  [OK] /sys/block stat updated")


def main():
    disk = sys.argv[1] if len(sys.argv) > 1 else "sda"
    disk = disk.replace("/dev/", "")

    print("Testing disk: /dev/" + disk)
    print("-" * 40)

    if NVDIMM_TAG in disk:
        print("NVDIMM detected (" + disk + "), skipping test.")
        sys.exit(0)

    in_proc_partitions(disk)
    in_proc_diskstats(disk)
    in_sys_block(disk)
    stat_file_nonempty(disk)
    stats_changed(disk)

    print("-" * 40)
    print("PASS: all stats checks completed for " + disk)


if __name__ == "__main__":
    main()
