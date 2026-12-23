#!/usr/bin/env python3
"""앱 아이콘 PNG(192/512) 생성 — Pillow 없이도 동작하는 최소 PNG 라이터."""
import struct, zlib, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

def png_bytes(size):
    # 그라데이션 배경 + 중앙 4각 별(스파클) 흰색
    rows = []
    cx = cy = size / 2
    for y in range(size):
        row = bytearray([0])  # filter type 0
        for x in range(size):
            # rounded-square mask
            r = size * 0.22
            dx = max(abs(x - size / 2) - (size / 2 - r), 0)
            dy = max(abs(y - size / 2) - (size / 2 - r), 0)
            inside = dx * dx + dy * dy <= r * r
            if not inside:
                row += bytes((0, 0, 0, 0)); continue
            t = (x + y) / (2 * size)
            r1, g1, b1 = 79, 70, 229
            r2, g2, b2 = 14, 116, 144
            rr = int(r1 + (r2 - r1) * t); gg = int(g1 + (g2 - g1) * t); bb = int(b1 + (b2 - b1) * t)
            # star shape: |u|^0.6 + |v|^0.6 <= k  (4-point sparkle)
            u = abs(x - cx) / (size * 0.30); v = abs(y - cy) / (size * 0.30)
            star = (u ** 0.55 + v ** 0.55) <= 1.0
            if star:
                rr = gg = bb = 255
            row += bytes((rr, gg, bb, 255))
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")

for s in (192, 512):
    (ROOT / "icons" / f"icon-{s}.png").write_bytes(png_bytes(s))
    print("written", s)
