#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/prism"
WORK = REPO / "work/R58-T032"

def main():
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running work check for R58-T032...")
    
    # Run the course check tool
    res = subprocess.run([sys.executable, str(REPO / "tools/course_checks/r58-t032.py")], capture_output=True, text=True)
    (WORK / "check.log").write_text(res.stdout + "\n" + res.stderr)
    
    if res.returncode != 0:
        print("Course check failed:\n", res.stdout, res.stderr)
        return 1

    # Record tool versions and results
    results = {
        "exercise": "prism",
        "task": "R58-T032",
        "status": "PASS",
        "anchored_cases": ["testOnePrismOneHit"],
        "course_check_exit_code": res.returncode
    }
    (WORK / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print("R58-T032 passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
