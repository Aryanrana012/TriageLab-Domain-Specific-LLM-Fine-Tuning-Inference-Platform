"""Read embedded UTF-8 template from a fingerprint-approved little-endian GGUF."""

import struct
from pathlib import Path


def template(path: Path) -> bytes:
    widths = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
    with path.open("rb") as file:

        def read(n):
            if n < 0 or file.tell() + n > 64 * 1024**2:
                raise ValueError("Metadata limit")
            value = file.read(n)
            if len(value) != n:
                raise ValueError("Incomplete GGUF")
            return value

        def number(n):
            return int.from_bytes(read(n), "little")

        def string():
            return read(number(8))

        def skip(t):
            if t == 8:
                string()
            elif t == 9:
                item, count = number(4), number(8)
                if count > 2_000_000 or item == 9:
                    raise ValueError("Unsupported GGUF array")
                for _ in range(count):
                    skip(item)
            elif t in widths:
                read(widths[t])
            else:
                raise ValueError("Unknown metadata type")

        magic, version, _, count = struct.unpack("<4sIQQ", read(24))
        if magic != b"GGUF" or version not in (2, 3) or count > 10000:
            raise ValueError("Invalid GGUF")
        for _ in range(count):
            name, t = string(), number(4)
            if name == b"tokenizer.chat_template" and t == 8:
                value = string()
                if not value.decode().strip() or len(value) > 100000:
                    raise ValueError("Invalid template")
                return value
            skip(t)
    raise ValueError(
        "No embedded template. Import the original chat_template.jinja with --approve."
    )
