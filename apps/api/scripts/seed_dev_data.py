#!/usr/bin/env python3
"""Convenience wrapper: run generate_sample_data.py for dev seeding."""

import subprocess
import sys

result = subprocess.run(
    [sys.executable, "scripts/generate_sample_data.py"],
    cwd=sys.argv[1] if len(sys.argv) > 1 else ".",
)
sys.exit(result.returncode)
