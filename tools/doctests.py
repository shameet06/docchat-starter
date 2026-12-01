"""Run the doctests in a Python file."""
import subprocess
import sys
from tools.safe import is_path_safe


def doctests(path):
    """Return the output from running a file's doctests."""
    if not is_path_safe(path):
        return "Invalid path"

    result = subprocess.run(
        [sys.executable, "-m", "doctest", "--verbose", path],
        capture_output=True,
        text=True,
        check=False,
    )

    return result.stdout + result.stderr