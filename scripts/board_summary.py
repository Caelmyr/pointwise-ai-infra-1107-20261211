#!/usr/bin/env python3
"""Summarize a FiberBath ``board`` JSON view as one line per job."""
import json
import sys


def main():
    board = json.load(sys.stdin)
    for job in board.get('jobs', []):
        reason = job.get('reason')
        code = reason.get('code') if isinstance(reason, dict) else None
        print(
            f"{job['job']:16s} goal={job['goal']:<2} "
            f"office={job['office']:<10} status={job['status']:<24} "
            f"tickets={job['tickets']} accepted={job['accepted']} reason={code}"
        )
    for office in board.get('offices', []):
        waiting = [(row['job'], row['status']) for row in office.get('waiting', [])]
        print(f"  desk {office['office']:<10} issued={office['issued']} "
              f"accepted={office['accepted']} waiting={waiting}")


if __name__ == '__main__':
    main()
