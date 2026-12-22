"""Lets "python -m todphod" work without installing anything."""
import sys

from .cli import main

sys.exit(main())
