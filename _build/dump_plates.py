"""List the drawable parts of every picture, numbered the way scenes refer to them.

    python dump_plates.py "The Linux Picture Book" [more stems]

Numbers count rect/circle/ellipse/polygon/path/line/polyline/text/use/image in
document order, skipping <defs> and friends - the same order anim.html uses.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRAW = {"rect", "circle", "ellipse", "polygon", "path", "line", "polyline", "text", "use", "image"}
SKIP = {"defs", "marker", "clipPath", "mask", "pattern", "symbol"}
ENT = {"&nbsp;": " ", "&middot;": "·", "&rarr;": "→", "&larr;": "←", "&ndash;": "–", "&mdash;": "—", "&times;": "×", "&hellip;": "…"}


def tag(e):
    return e.tag.split("}")[-1]


def plates(text):
    """Yield (spread id, svg source, caption) for each picture that has an svg."""
    for m in re.finditer(r'<section class="spread[^"]*"[^>]*?id="([^"]+)".*?</section>', text, re.S):
        body = m.group(0)
        p = body.find('<div class="plate"')
        if p < 0:
            continue
        svg = re.search(r"<svg.*?</svg>", body[p:], re.S)
        if not svg:
            continue
        cap = re.search(r'class="caption">(.*?)</div>', body[p:], re.S)
        yield m.group(1), svg.group(0), re.sub(r"<[^>]+>", "", cap.group(1)).strip() if cap else ""


def parse(svg):
    for k, v in ENT.items():
        svg = svg.replace(k, v)
    svg = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#)", "&amp;", svg)
    return ET.fromstring(svg)


def compose(m, t):
    for name, args in re.findall(r"(\w+)\(([^)]*)\)", t or ""):
        a = [float(x) for x in re.split(r"[\s,]+", args.strip()) if x]
        tx, ty, s = m
        if name == "translate":
            m = (tx + s * a[0], ty + s * (a[1] if len(a) > 1 else 0), s)
        elif name == "scale":
            m = (tx, ty, s * a[0])
    return m


def parts(root):
    out = []

    def walk(e, m):
        if tag(e) in SKIP:
            return
        m = compose(m, e.get("transform"))
        if tag(e) in DRAW:
            out.append((e, m))
            return
        for c in e:
            walk(c, m)

    walk(root, (0, 0, 1))
    return out


def describe(e, m):
    f = lambda k: float(re.sub(r"[^\d.\-]", "", e.get(k) or "0") or 0)
    X = lambda v: round(m[0] + m[2] * v)
    Y = lambda v: round(m[1] + m[2] * v)
    t = tag(e)
    cls = e.get("class") or ""
    dash = "~" if "flow" in cls.split() else ""
    if t == "text":
        s = re.sub(r"\s+", " ", "".join(e.itertext())).strip()
        return f"'{s[:30]}'{X(f('x'))},{Y(f('y'))}"
    if t == "rect":
        return f"R{X(f('x'))},{Y(f('y'))},{round(m[2]*f('width'))}x{round(m[2]*f('height'))}"
    if t == "circle":
        return f"C{X(f('cx'))},{Y(f('cy'))},{round(m[2]*f('r'))}"
    if t == "ellipse":
        return f"E{X(f('cx'))},{Y(f('cy'))}"
    if t == "line":
        return f"L{dash}{X(f('x1'))},{Y(f('y1'))}>{X(f('x2'))},{Y(f('y2'))}"
    if t == "use":
        h = e.get("href") or e.get("{http://www.w3.org/1999/xlink}href") or ""
        return f"U{h}{X(f('x'))},{Y(f('y'))}"
    d = re.sub(r"\s+", " ", e.get("d") or e.get("points") or "")
    off = f"+{round(m[0])},{round(m[1])}" if m[:2] != (0, 0) else ""
    return f"P{dash}{off}[{d[:44]}]"


def main():
    for stem in sys.argv[1:]:
        text = (ROOT / f"{stem}.html").read_text(encoding="utf-8")
        print(f"### {stem}")
        for sid, svg, cap in plates(text):
            root = parse(svg)
            print(f"\n= {sid} {(root.get('viewBox') or '')[4:]} | {cap[:110]}")
            print(" ".join(f"{i}{describe(e, m)}" for i, (e, m) in enumerate(parts(root))))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
