"""Entry point for `python -m englisheslint`."""

import sys

from englisheslint.cli import main

if __name__ == "__main__":
    sys.exit(main())
