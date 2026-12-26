"""Allow running the CLI with `python -m dinosaur_combined`."""

import sys

from dinosaur_combined.cli import main

if __name__ == "__main__":
    sys.exit(main())
