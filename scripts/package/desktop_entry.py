"""Launch the native macOS/Linux package and include background reading in its self-test."""
from Application import main


if __name__ == "__main__":
    raise SystemExit(main(test_background=True))
