"""Compatibility shim for kage.widget_gate."""
import sys

from kage.widget_gate import main

if __name__ == "__main__":
    sys.exit(main())
