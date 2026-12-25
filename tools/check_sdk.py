"""Verify the pinned SDK startup object before packaging a PoorDS4 release."""
import argparse
import hashlib
from pathlib import Path


# Unmodified ps5-payload-dev/sdk dfcd88c, Ubuntu 24.04 clang-18, LLD 23.1.3.
STARTUP_SHA256 = "ac2734a43fccb160c43a703666fd831402572a5807ace8f2f2c487fa605a80f5"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk", type=Path)
    args = parser.parse_args()
    startup = args.sdk / "target" / "lib" / "crt1.o"
    try:
        digest = hashlib.sha256(startup.read_bytes()).hexdigest()
    except OSError as exc:
        parser.error(f"Cannot read SDK startup object ({exc}). See docs/BUILD.md.")
    if digest != STARTUP_SHA256:
        parser.error(f"Unexpected SDK startup object ({digest}). "
                     "Use the pinned release SDK in docs/BUILD.md.")
    print("PoorDS4 release SDK startup verified (dfcd88c).")


if __name__ == "__main__":
    main()
