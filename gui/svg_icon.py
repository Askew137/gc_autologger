"""
Tiny SVG icon renderer for the Geocaching.com cache type icons (no external dependencies).

Two ways to show the polygons:
  * to_svg(): an SVG file that macOS loads natively (Tk "nsimage"), resolution independent = sharp on retina.
  * render_pil(): supersampled, anti-aliased bitmap (used where Tk scales bitmaps by the display DPI).

Supported SVG subset (all the GC icons need): <circle>, <ellipse>, <path> (M L H V C S Q T A Z, absolute and
relative), <g fill=...>. A path with holes (e.g. the "?" or the envelope lines) is drawn as the glyph colour
plus "hole" polygons painted in the colour found beneath them, so no even-odd fill support is needed.
"""

import atexit
import itertools
import math
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from typing import Callable, List, Optional, Sequence, Tuple

Point = Tuple[float, float]
Poly = Tuple[str, List[Point]]          # (fill colour "#rrggbb", points in viewBox units)

VIEWBOX = 48.0
ERASE = "none"      # pseudo colour of a polygon that cuts a transparent hole into what was drawn before
_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_TOKEN = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|" + _NUM.pattern)


# ------------------------------------------------------------------ path flattening
def _arc_points(p0: Point, rx: float, ry: float, phi_deg: float, large: int, sweep: int, p1: Point) -> List[Point]:
    x1, y1 = p0
    x2, y2 = p1
    if rx == 0 or ry == 0 or (x1 == x2 and y1 == y2):
        return [p1]
    rx, ry = abs(rx), abs(ry)
    phi = math.radians(phi_deg)
    cp, sp = math.cos(phi), math.sin(phi)
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
    lam = (x1p ** 2) / (rx ** 2) + (y1p ** 2) / (ry ** 2)
    if lam > 1:
        s = math.sqrt(lam)
        rx, ry = rx * s, ry * s
    num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
    den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
    coef = math.sqrt(max(0.0, num / den)) if den else 0.0
    if large == sweep:
        coef = -coef
    cxp, cyp = coef * rx * y1p / ry, -coef * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2

    def angle(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    th1 = angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dth = angle((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dth > 0:
        dth -= 2 * math.pi
    elif sweep and dth < 0:
        dth += 2 * math.pi
    steps = max(4, int(abs(dth) / (math.pi / 16)) + 1)
    pts = []
    for i in range(1, steps + 1):
        t = th1 + dth * i / steps
        x = cp * rx * math.cos(t) - sp * ry * math.sin(t) + cx
        y = sp * rx * math.cos(t) + cp * ry * math.sin(t) + cy
        pts.append((x, y))
    pts[-1] = p1
    return pts


def _bezier(pts: Sequence[Point], steps: int = 14) -> List[Point]:
    out = []
    n = len(pts) - 1
    for i in range(1, steps + 1):
        t = i / steps
        # de Casteljau
        cur = list(pts)
        for _ in range(n):
            cur = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(cur, cur[1:])]
        out.append(cur[0])
    return out


def flatten_path(d: str) -> List[List[Point]]:
    """Convert SVG path data to a list of closed polylines (one per sub path)."""
    tokens = _TOKEN.findall(d)
    contours: List[List[Point]] = []
    cur: List[Point] = []
    pos = (0.0, 0.0)
    start = (0.0, 0.0)
    last_ctrl: Optional[Point] = None
    last_cmd = ""
    i = 0
    cmd = ""

    def num() -> float:
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    while i < len(tokens):
        if re.match(r"[A-Za-z]", tokens[i]):
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                if cur:
                    contours.append(cur)
                cur = []
                pos = start
                last_ctrl = None
                last_cmd = "z"
                continue
        elif cmd in "Mm":   # extra coordinate pairs after a moveto are implicit linetos
            cmd = "L" if cmd == "M" else "l"
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = pos if rel else (0.0, 0.0)
        if c == "M":
            if cur:
                contours.append(cur)
            pos = (ox + num(), oy + num())
            start = pos
            cur = [pos]
            last_ctrl = None
        elif c == "L":
            pos = (ox + num(), oy + num())
            cur.append(pos)
            last_ctrl = None
        elif c == "H":
            pos = ((pos[0] if rel else 0.0) + num(), pos[1])
            cur.append(pos)
            last_ctrl = None
        elif c == "V":
            pos = (pos[0], (pos[1] if rel else 0.0) + num())
            cur.append(pos)
            last_ctrl = None
        elif c in "CS":
            if c == "C":
                p1 = (ox + num(), oy + num())
            else:
                p1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) if (last_ctrl and last_cmd in "cs") else pos
            p2 = (ox + num(), oy + num())
            p3 = (ox + num(), oy + num())
            cur.extend(_bezier([pos, p1, p2, p3]))
            pos, last_ctrl = p3, p2
        elif c in "QT":
            if c == "Q":
                p1 = (ox + num(), oy + num())
            else:
                p1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) if (last_ctrl and last_cmd in "qt") else pos
            p2 = (ox + num(), oy + num())
            cur.extend(_bezier([pos, p1, p2]))
            pos, last_ctrl = p2, p1
        elif c == "A":
            rx, ry, rot = num(), num(), num()
            large, sweep = int(num()), int(num())
            p1 = (ox + num(), oy + num())
            cur.extend(_arc_points(pos, rx, ry, rot, large, sweep, p1))
            pos, last_ctrl = p1, None
        else:
            raise ValueError(f"Unsupported SVG path command {cmd!r}")
        last_cmd = cmd.lower()
    if cur:
        contours.append(cur)
    return [c for c in contours if len(c) >= 3]


# ------------------------------------------------------------------ geometry helpers
def _inside(pt: Point, poly: Sequence[Point]) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    j = n - 1
    for k in range(n):
        xi, yi = poly[k]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = k
    return inside


def _probe_points(poly: Sequence[Point]) -> List[Point]:
    n = len(poly)
    return [poly[(n * k) // 5] for k in range(5)]


def _contained_in(inner: Sequence[Point], outer: Sequence[Point]) -> bool:
    votes = sum(1 for p in _probe_points(inner) if _inside(p, outer))
    return votes >= 3


def clip_halfplane(poly: Sequence[Point], a: float, b: float, c: float) -> List[Point]:
    """Keep the part of `poly` where a*x + b*y + c >= 0 (Sutherland-Hodgman)."""
    out: List[Point] = []
    n = len(poly)
    for k in range(n):
        p, q = poly[k], poly[(k + 1) % n]
        fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


# ------------------------------------------------------------------ SVG -> polygons
def _circle(cx: float, cy: float, rx: float, ry: float, n: int = 160) -> List[Point]:
    return [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def load_svg(path: str, colour: Optional[str] = None) -> List[Poly]:
    """
    Parse an SVG into painter-ordered polygons scaled to the 48x48 viewBox used here.
    Elements without a fill use black (SVG default); `colour` recolours every shape (single colour icons).
    """
    root = ET.parse(path).getroot()
    polys: List[Poly] = []

    def beneath(pt: Point) -> Optional[str]:
        for colour, pts in reversed(polys):
            if _inside(pt, pts):
                return colour
        return None

    def walk(el, inherited_fill: Optional[str]):
        tag = el.tag.split("}")[-1]
        fill = el.get("fill", inherited_fill)
        if tag == "g":
            for ch in el:
                walk(ch, fill)
            return
        if not fill or fill == "none":
            return
        if tag == "circle":
            r = float(el.get("r"))
            polys.append((fill, _circle(float(el.get("cx")), float(el.get("cy")), r, r)))
        elif tag == "ellipse":
            polys.append((fill, _circle(float(el.get("cx")), float(el.get("cy")), float(el.get("rx")), float(el.get("ry")))))
        elif tag == "rect":
            x0, y0 = float(el.get("x", 0)), float(el.get("y", 0))
            x1, y1 = x0 + float(el.get("width")), y0 + float(el.get("height"))
            polys.append((fill, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
        elif tag == "polygon":
            nums = [float(v) for v in _NUM.findall(el.get("points", ""))]
            pts = list(zip(nums[0::2], nums[1::2]))
            if len(pts) >= 3:
                polys.append((fill, pts))
        elif tag == "path":
            contours = flatten_path(el.get("d", ""))
            depth = [sum(1 for j, o in enumerate(contours) if j != i and _contained_in(c, o)) for i, c in enumerate(contours)]
            base = list(polys)                      # what is beneath this path
            new: List[Poly] = []
            for level in range(max(depth, default=-1) + 1):
                for c, dpt in zip(contours, depth):
                    if dpt != level:
                        continue
                    if level % 2 == 0:
                        new.append((fill, c))
                    else:   # hole: paint with the colour that is visible under this path
                        colour = ERASE        # nothing beneath: punch a transparent hole
                        for col, pts in reversed(base):
                            if _inside(_probe_points(c)[0], pts):
                                colour = col
                                break
                        new.append((colour, c))
            polys.extend(new)

    for child in root:
        walk(child, "#000000")

    vb = (root.get("viewBox") or "0 0 48 48").replace(",", " ").split()
    vx, vy, vw, vh = (float(v) for v in vb)
    k = VIEWBOX / max(vw, vh)
    if k != 1.0 or vx or vy:
        polys = [(c, [((x - vx) * k, (y - vy) * k) for x, y in pts]) for c, pts in polys]
    if colour:
        polys = [(c if c == ERASE else colour, pts) for c, pts in polys]
    return polys


def clip_icon(polys: Sequence[Poly], a: float, b: float, c: float) -> List[Poly]:
    out = []
    for colour, pts in polys:
        clipped = clip_halfplane(pts, a, b, c)
        if len(clipped) >= 3:
            out.append((colour, clipped))
    return out


def transform_icon(polys: Sequence[Poly], scale: float = 1.0, dx: float = 0.0, dy: float = 0.0) -> List[Poly]:
    """Scale about the centre of the viewBox, then shift."""
    m = VIEWBOX / 2
    return [(col, [(m + (x - m) * scale + dx, m + (y - m) * scale + dy) for x, y in pts]) for col, pts in polys]


def split_icon(first: Sequence[Poly], second: Sequence[Poly], line_width: float = 1.8) -> List[Poly]:
    """
    Combine two icons into one circle cut by a thin white line from the top right to the bottom left (45 degrees):
    `first` keeps the upper left half, `second` the lower right half.
    """
    upper_left = clip_icon(first, -1.0, -1.0, VIEWBOX)       # x + y <= 48
    lower_right = clip_icon(second, 1.0, 1.0, -VIEWBOX)      # x + y >= 48
    r = VIEWBOX / 2
    k = r / math.sqrt(2)
    p_a, p_b = (r + k, r - k), (r - k, r + k)               # line end points on the circle edge
    w = line_width / 2 / math.sqrt(2)
    divider = [(p_a[0] - w, p_a[1] - w), (p_a[0] + w, p_a[1] + w), (p_b[0] + w, p_b[1] + w), (p_b[0] - w, p_b[1] - w)]
    return upper_left + lower_right + [("#ffffff", divider)]


# ------------------------------------------------------------------ colour helpers
def _rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def dim_icon(polys: Sequence[Poly], background: str, keep: float = 0.35) -> List[Poly]:
    """Greyscale version blended into `background` (used for 'switched off')."""
    br, bg_, bb = _rgb(background)
    out = []
    for colour, pts in polys:
        if colour == ERASE:
            out.append((colour, pts))
            continue
        r, g, b = _rgb(colour)
        grey = 0.30 * r + 0.59 * g + 0.11 * b
        mixed = tuple(int(round(keep * grey + (1 - keep) * bk)) for bk in (br, bg_, bb))
        out.append(("#%02x%02x%02x" % mixed, pts))
    return out


# ------------------------------------------------------------------ drawing
def to_svg(polys: Sequence[Poly]) -> str:
    """
    SVG document (viewBox 48x48) of the polygons, e.g. for the native macOS image loader.
    ERASE polygons (holes) are merged into the path of the shape that contains them (even-odd fill).
    """
    groups: List[List] = []                      # [colour, [contours]]
    for colour, pts in polys:
        if colour != ERASE:
            groups.append([colour, [list(pts)]])
            continue
        probe = _probe_points(pts)[0]
        for g in reversed(groups):
            if _inside(probe, g[1][0]):
                g[1].append(list(pts))
                break
    body = "".join(
        '<path fill="{}" fill-rule="evenodd" d="{}"/>'.format(
            colour, " ".join("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in c) + " Z" for c in contours))
        for colour, contours in groups
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">{body}</svg>'


def render_pil(polys: Sequence[Poly], px: int, supersample: int = 4):
    """Anti-aliased RGBA bitmap of `px` x `px` pixels with transparent corners."""
    from PIL import Image, ImageDraw
    big = px * supersample
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    k = big / VIEWBOX
    for colour, pts in polys:
        draw.polygon([(a * k, b * k) for a, b in pts], fill=(0, 0, 0, 0) if colour == ERASE else colour)
    return img.resize((px, px), Image.LANCZOS)


# ------------------------------------------------------------------ macOS native image
_svg_dir: Optional[str] = None
_svg_counter = itertools.count()


def native_image(widget, polys: Sequence[Poly], size: int) -> str:
    """
    macOS: name of a Tk "nsimage" that shows the polygons as an SVG `size` points wide. macOS renders it at the
    real screen resolution (an ordinary Tk bitmap is stretched 2x on a retina display = blurry).
    The temporary SVG file lives until the app exits. Raises if this Tk has no nsimage support.
    """
    global _svg_dir
    if _svg_dir is None:
        _svg_dir = tempfile.mkdtemp(prefix="gc_autologger_icons_")
        atexit.register(shutil.rmtree, _svg_dir, True)
    path = os.path.join(_svg_dir, f"icon_{next(_svg_counter)}.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_svg(polys))
    return str(widget.tk.call("image", "create", "nsimage", "-source", path, "-as", "file",
                              "-width", size, "-height", size))
