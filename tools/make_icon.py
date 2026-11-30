"""Draws the HA Agents icon (house + terminal prompt + three agent dots) as PNG, no deps.
Anti-aliasing from signed distances: coverage = clamp(0.5 - d)."""
import math, struct, sys, zlib

def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def seg(px, py, ax, ay, bx, by):
    vx, vy, wx, wy = bx-ax, by-ay, px-ax, py-ay
    t = clamp((wx*vx+wy*vy)/(vx*vx+vy*vy))
    return math.hypot(wx-t*vx, wy-t*vy)
def rrect(px, py, cx, cy, hw, hh, r):
    qx, qy = abs(px-cx)-hw+r, abs(py-cy)-hh+r
    return math.hypot(max(qx,0), max(qy,0)) + min(max(qx,qy),0) - r
def mix(c1, c2, t): return tuple(c1[i]+(c2[i]-c1[i])*t for i in range(3))
def hexc(h): return tuple(int(h[i:i+2],16) for i in (1,3,5))

def render(W, H, draw_bg=True):
    s = W/512.0
    bg1, bg2 = hexc("#1e1e2e"), hexc("#313244")
    blue, white = hexc("#89b4fa"), hexc("#cdd6f4")
    dots = [(hexc("#f9e2af"), 300), (hexc("#a6e3a1"), 340), (hexc("#f5c2e7"), 380)]
    # house outline (roof + walls) as polyline, stroke width 30
    house = [(96,262),(256,118),(416,262),(416,410),(96,410),(96,262)]
    rows = []
    for y in range(H):
        row = bytearray([0])
        for x in range(W):
            px, py = (x+0.5)/s, (y+0.5)/s
            if W != H:  # wide logo: icon on the left, centred vertically
                px, py = (x+0.5)*512/H, (y+0.5)*512/H
            col, a = (0,0,0), 0.0
            d = rrect(px, py, 256, 256, 256, 256, 104)
            cov = clamp(0.5 - d*s)
            if cov > 0:
                col = mix(bg1, bg2, clamp(py/512)); a = cov
                # house stroke
                dh = min(seg(px,py,*house[i],*house[i+1]) for i in range(len(house)-1)) - 15
                c = clamp(0.5 - dh*s)
                col = mix(col, blue, c)
                # prompt ">" and "_"
                dp = min(seg(px,py,170,262,226,306), seg(px,py,226,306,170,350)) - 15
                col = mix(col, white, clamp(0.5 - dp*s))
                du = seg(px,py,252,352,330,352) - 15
                col = mix(col, white, clamp(0.5 - du*s))
                # three agent dots in the roof line area (top right)
                for dc, cx in dots:
                    dd = math.hypot(px-cx, py-272) - 15
                    col = mix(col, dc, clamp(0.5 - dd*s))
            row += bytes([int(round(col[0])), int(round(col[1])), int(round(col[2])), int(round(a*255))])
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t+d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

W, H, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
open(out, "wb").write(render(W, H))
