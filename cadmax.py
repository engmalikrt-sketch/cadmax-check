"""Run CadMax Check from a terminal."""

import sys

from cadmax_check.core import main


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    sys.exit(main())
