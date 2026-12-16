"""Run the desktop editor's synthetic suite. Missing or skipped coverage is not green."""
import os
import sys
import unittest
from pathlib import Path


def main():
    if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        raise SystemExit("Select the offscreen QPA platform for the synthetic suite.")
    tests = Path("linux/tests")
    if not tests.is_dir():
        raise SystemExit("The Linux editor tests are missing.")
    suite = unittest.defaultTestLoader.discover(str(tests))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(not result.wasSuccessful() or not result.testsRun or bool(result.skipped))


if __name__ == "__main__":
    sys.exit(main())
