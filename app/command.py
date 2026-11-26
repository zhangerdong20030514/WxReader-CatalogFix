"""Entry point for the portable Python wheel, whose application modules live under one namespace."""
from pathlib import Path
import sys


def main():
    root = str(Path(__file__).resolve().parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from Application import main as start
    return start()
