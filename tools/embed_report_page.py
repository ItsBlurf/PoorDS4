# SPDX-License-Identifier: GPL-3.0-or-later
"""Embed the offline dashboard into the optional PS5 web companion."""
from pathlib import Path
import sys


def embed(source, output):
    data = source.read_text(encoding="utf-8").encode("utf-8")
    if not data or len(data) > 256 * 1024 or b"\0" in data:
        raise ValueError("Invalid or oversized dashboard")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="ascii", newline="\n") as stream:
        stream.write("#include <stddef.h>\nconst unsigned char web_page[] = {\n")
        for i in range(0, len(data), 24):
            stream.write(",".join(map(str, data[i:i+24])) + ",\n")
        stream.write("};\nconst size_t web_page_size = sizeof(web_page);\n")


if __name__ == "__main__":
    embed(Path(sys.argv[1]), Path(sys.argv[2]))
