"""Generate the desktop app icons with the standard library only.

Draws a gold faceted-gem mark on the brand's ink background and writes the PNG
sizes the Tauri bundle expects, plus a Windows .ico assembled from PNG frames.
Run from the repository root: python3 scripts/make_icons.py
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "desktop" / "src-tauri" / "icons"

BG = (23, 20, 11)
GOLD = (212, 178, 106)
GOLD_LIGHT = (232, 199, 127)
GOLD_DARK = (163, 133, 74)


def gem(x: float, y: float) -> tuple[int, int, int] | None:
    """Return the colour for a point in a 0..1 square, or None for background."""
    # Diamond: |x-0.5|/0.34 + |y-0.5|/0.40 <= 1
    dx, dy = abs(x - 0.5) / 0.34, abs(y - 0.5) / 0.40
    if dx + dy > 1.0:
        return None
    # Simple facet shading, mirrored left/right.
    if abs(x - 0.5) < 0.02:
        return GOLD_LIGHT
    if dy > 0.45:
        return GOLD_DARK
    if y < 0.5:
        return GOLD_LIGHT if x < 0.5 else GOLD
    return GOLD if x < 0.5 else GOLD_DARK


def png_bytes(size: int) -> bytes:
    rows = bytearray()
    for py in range(size):
        rows.append(0)  # filter type: none
        y = (py + 0.5) / size
        for px in range(size):
            x = (px + 0.5) / size
            colour = gem(x, y)
            if colour is None:
                # Soft vignette so the icon is not a flat block.
                shade = int(12 * (1 - ((x - 0.5) ** 2 + (y - 0.5) ** 2) * 2))
                rgb = tuple(max(0, c + shade) for c in BG)
            else:
                rgb = colour
            rows.extend(rgb)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


def ico_bytes(sizes: list[int]) -> bytes:
    frames = [(s, png_bytes(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries, payload = b"", b""
    for size, data in frames:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        payload += data
    return header + entries + payload


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size in {"32x32.png": 32, "128x128.png": 128, "128x128@2x.png": 256,
                       "icon.png": 512, "source.png": 1024}.items():
        (OUT / name).write_bytes(png_bytes(size))
    (OUT / "icon.ico").write_bytes(ico_bytes([16, 32, 48, 256]))
    print(f"Wrote icons to {OUT}")


if __name__ == "__main__":
    main()
