"""Génère les icônes PNG (fer à cheval blanc sur fond vert) sans dépendance externe."""
import math, os, struct, zlib
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "static", "icons")

def png(path, size):
    bg1, bg2, fg = (15, 61, 46), (31, 122, 85), (255, 255, 255)
    rows = []
    cx, cy = size / 2, size * 0.47
    R, r = size * 0.30, size * 0.19
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            t = (x + y) / (2 * size)
            col = tuple(int(a + (b - a) * t) for a, b in zip(bg1, bg2))
            dx, dy = x + .5 - cx, y + .5 - cy
            d = math.hypot(dx, dy)
            in_ring = r <= d <= R and dy <= 0                 # arc supérieur
            leg = r <= abs(dx) <= R and 0 < dy <= size * 0.22  # branches qui descendent
            if in_ring or leg:
                col = fg
            row += bytes(col)
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    open(path, "wb").write(data)

os.makedirs(OUT, exist_ok=True)
for name, s in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)):
    png(os.path.join(OUT, name), s)
print("icônes générées")
