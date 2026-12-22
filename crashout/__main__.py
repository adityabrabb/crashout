"""Lets "python -m crashout" work without installing anything."""
import sys

from .cli import main

sys.exit(main())
