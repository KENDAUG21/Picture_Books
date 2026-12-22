"""Give every picture its own looping scene, in the style of The CySA+ Animated
Picture Book.

Scenes live in _build/scenes/*.txt and are played by _build/anim.html. This
script checks each scene against the real picture, then writes the player and the
scenes into the book. Safe to run again: it replaces its earlier block.

    python animate.py            check and write every book
    python animate.py --check    check only

Scene files
    ### <book file name without .html>
    = <spread id>
    <op> ... ; <op> ...          one or more ops, separated by ; or new lines

Numbers are picture parts as listed by dump_plates.py; 3-6 means 3,4,5,6.
A route is  x,y>x,y>...  or  @7 (along part 7), @7r (backwards), @7.1 (its 2nd stroke).
Options: d<sec> length, b<sec> delay, n<count>, a colour letter
(b blue, r coral, g mint, y marigold, p plum, k ink) and "a label".

    mv ROUTE            packets keep travelling           mv @7 b n3 "GET"
    go STEP | STEP ...  one after another; a step is a route or "hl 3 4", and may
                        end in ok or no                   go @7 "SYN" | @7r g "ACK" ok
    seq 1 2 3           a highlight walks through parts
    hl/ping/blink/evap/spin/bob 1 2      pop 1 2,3 4 (comma = together)
    lines/type/draw/gx/gy 1 2            slide 1 2 +30,0
    swap 4 "a|b"        text changes      scan x,y,w,h [h]   bar x,y,w,h [0.6]
    ok/no x,y           stamp             gear/clock/rad x,y[,r]
    fall x,y,w,h        dots drop         wave x,y,w,h [sq]
"""
import json
import re
import sys
from pathlib import Path

import dump_plates as dp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
START, END = "<!-- pb-anim:start -->", "<!-- pb-anim:end -->"
SKIP = {"The CySA+ Animated Picture Book"}  # the model for this style; animates itself
IDS = {"seq", "hl", "ping", "blink", "evap", "spin", "bob", "lines", "type", "draw", "gx", "gy", "slide", "swap", "pop"}
AT = {"scan": 4, "bar": 4, "fall": 4, "wave": 4, "ok": 2, "no": 2, "gear": 2, "clock": 2, "rad": 2}
NUM = r"-?(?:\d+(?:\.\d+)?|\.\d+)"


class Bad(Exception):
    pass


def tokens(s):
    return re.findall(r'"[^"]*"|\S+', s)


def split(s, sep):
    """Split on sep outside quotes."""
    return [p.strip() for p in re.split(re.escape(sep) + r'(?=(?:[^"]*"[^"]*")*[^"]*$)', s) if p.strip()]


def parse_op(src, els, view):
    toks = tokens(src)
    op, rest = toks[0], toks[1:]
    W, H = view

    def part(n, want=None):
        n = int(n)
        if n >= len(els):
            raise Bad(f"part {n} does not exist (picture has {len(els)})")
        t = dp.tag(els[n][0])
        if want and t not in want:
            raise Bad(f"part {n} is a {t}, need {'/'.join(sorted(want))}")
        return n

    def point(s):
        x, y = (float(v) for v in s.split(","))
        if not (-5 <= x <= W + 5 and -5 <= y <= H + 5):
            raise Bad(f"point {s} is outside the {W:g}x{H:g} picture")
        return [x, y]

    def path(t):
        m = re.fullmatch(r"@(\d+)(?:\.(\d))?(r?)", t)
        if m:
            r = {"el": part(m[1], {"path", "line", "polyline"})}
            if m[2]:
                r["sub"] = int(m[2])
            if m[3]:
                r["rev"] = True
            return r
        if re.fullmatch(r"[\d.,>\-]+", t) and ">" in t:
            return {"pts": [point(p) for p in t.split(">")]}
        return None

    def common(t, o):
        if t[0] == '"':
            o["t"] = t[1:-1]
        elif re.fullmatch(r"d" + NUM, t):
            o["d"] = float(t[1:])
        elif re.fullmatch(r"b" + NUM, t):
            o["b"] = float(t[1:])
        elif re.fullmatch(r"n\d+", t):
            o["n"] = int(t[1:])
        elif re.fullmatch(r"[brgypk]+", t) and (len(t) == 1 or op == "fall"):
            o["c"] = t
        else:
            return False
        return True

    def idlist(t):
        m = re.fullmatch(r"(\d+)-(\d+)", t)
        if m:
            return [part(i) for i in range(int(m[1]), int(m[2]) + 1)]
        return [part(t)] if t.isdigit() else None

    o = {"op": op}
    if op == "go":
        o["steps"] = []
        body = src[2:].strip()
        for raw in split(body, "|"):
            s = {}
            hl = False
            for t in tokens(raw):
                p = path(t)
                if p:
                    s["path"] = p
                elif t == "hl":
                    hl = True
                elif t in ("ok", "no"):
                    s["end"] = t == "ok"
                elif idlist(t) and hl:
                    s.setdefault("hl", []).extend(idlist(t))
                elif not common(t, s):
                    raise Bad(f"don't understand '{t}'")
            if "path" not in s and "hl" not in s:
                raise Bad(f"step '{raw}' has no route")
            o["steps"].append(s)
        return o
    if op == "mv":
        for t in rest:
            p = path(t)
            if p:
                o["path"] = p
            elif not common(t, o):
                raise Bad(f"don't understand '{t}'")
        if "path" not in o:
            raise Bad("mv needs a route")
        return o
    if op in AT:
        for t in rest:
            if re.fullmatch(NUM + r"(," + NUM + r")+", t):
                a = [float(v) for v in t.split(",")]
                if len(a) == 3 and AT[op] == 2:
                    o["r"] = a.pop()
                if len(a) != AT[op]:
                    raise Bad(f"{op} needs {AT[op]} numbers, got '{t}'")
                point(f"{a[0]},{a[1]}")
                if AT[op] == 4:
                    point(f"{a[0] + a[2]},{a[1] + a[3]}")
                o["at"] = a
            elif t in ("h", "sq"):
                o["dir"] = t
            elif op == "bar" and re.fullmatch(r"0?\.\d+|1", t):
                o["to"] = float(t)
            elif not common(t, o):
                raise Bad(f"don't understand '{t}'")
        if "at" not in o:
            raise Bad(f"{op} needs a position")
        return o
    if op in IDS:
        ids = []
        if op == "pop":
            # a comma keeps parts together: 1,2 pops both at once
            sets = []
            for t in rest:
                if re.fullmatch(r"[\d,\-]+", t):
                    sets.append([i for q in t.split(",") for i in idlist(q)])
                elif not common(t, o):
                    raise Bad(f"don't understand '{t}'")
            if not sets:
                raise Bad("pop needs parts")
            o["sets"] = sets
            return o
        for t in rest:
            m = re.fullmatch(r"([+-]\d+),([+-]?\d+)", t)
            if op == "slide" and m:
                o["by"] = [int(m[1]), int(m[2])]
            elif idlist(t):
                ids += idlist(t)
            elif not common(t, o):
                raise Bad(f"don't understand '{t}'")
        if not ids:
            raise Bad(f"{op} needs parts")
        if op in ("type", "swap"):
            for i in ids:
                part(i, {"text"})
        if op == "draw":
            for i in ids:
                part(i, {"path", "line", "polyline", "polygon", "circle", "ellipse", "rect"})
        if op == "swap":
            if "t" not in o:
                raise Bad('swap needs "words"')
            o["list"] = o.pop("t").split("|")
        if op == "slide" and "by" not in o:
            raise Bad("slide needs +dx,dy")
        o["ids"] = ids
        return o
    raise Bad(f"unknown op '{op}'")


def words(els):
    """Rough boxes of the picture's own text, so fixed extras don't sit on it."""
    out = []
    for e, m in els:
        if dp.tag(e) != "text":
            continue
        t = " ".join("".join(e.itertext()).split())
        cls = (e.get("class") or "").split()
        w = len(t) * (6.3 if "sm" in cls else 7.4) * m[2]
        x = m[0] + m[2] * float(e.get("x") or 0)
        y = m[1] + m[2] * float(e.get("y") or 0)
        x -= {"middle": w / 2, "end": w}.get(e.get("text-anchor"), 0)
        out.append((x, y - 9, x + w, y + 2, t))
    return out


def clash(o, texts):
    if o["op"] not in ("bar", "gear", "clock", "ok", "no", "wave"):
        return
    a, r = o["at"], o.get("r", 12 if o["op"] in ("gear", "clock") else 9)
    b = (a[0], a[1], a[0] + a[2], a[1] + a[3]) if len(a) == 4 else (a[0] - r, a[1] - r, a[0] + r, a[1] + r)
    for x0, y0, x1, y1, t in texts:
        if b[0] < x1 and b[2] > x0 and b[1] < y1 and b[3] > y0:
            raise Bad(f"covers the text '{t[:40]}' (about {x0:.0f},{y0:.0f} to {x1:.0f},{y1:.0f})")


def load():
    """{stem: {spread id: [source ops]}}"""
    books, book, sid = {}, None, None
    for f in sorted((HERE / "scenes").glob("*.txt")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith("### "):
                book, sid = books.setdefault(line[4:].strip(), {}), None
            elif line.startswith("= "):
                sid = line[2:].strip()
                book[sid] = []
            else:
                book[sid] += [(f"{f.name}:{n}", s) for s in split(line, ";")]
    return books


def main():
    check = "--check" in sys.argv
    player = (HERE / "anim.html").read_text(encoding="utf-8").strip()
    books, errors, done, scenes = load(), [], 0, 0
    todo = []
    for file in sorted(ROOT.glob("*Picture Book.html")):
        if file.stem in SKIP:
            continue
        text = file.read_text(encoding="utf-8")
        mine = dict(books.pop(file.stem, {}))
        out = {}
        for sid, svg, _ in dp.plates(text):
            root = dp.parse(svg)
            vb = [float(v) for v in root.get("viewBox").split()]
            els = dp.parts(root)
            texts = words(els)
            src = mine.pop(sid, None)
            if src is None:
                todo.append(f"{file.stem} / {sid}")
                continue
            out[sid] = []
            for where, s in src:
                try:
                    o = parse_op(s, els, (vb[2], vb[3]))
                    clash(o, texts)
                    out[sid].append(o)
                except Bad as e:
                    errors.append(f"{where} [{file.stem} / {sid}] {s}\n      {e}")
        errors += [f"{file.stem}: no picture on spread '{s}'" for s in mine]
        scenes += len(out)
        if check or errors:
            continue
        data = json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        block = f"{START}\n<script>window.PB_SCENES={data};</script>\n{player}\n{END}\n"
        text = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", text, flags=re.S)
        i = text.rfind("</body>")
        file.write_text(text[:i] + block + text[i:] if i >= 0 else text + block, encoding="utf-8")
        done += 1
    errors += [f"no such book: {b}" for b in books]
    for e in errors:
        print("  ERROR", e)
    if todo:
        print(f"  {len(todo)} pictures without a scene:", *(todo[:12]), sep="\n    ")
    print(f"{scenes} scenes checked, {len(errors)} errors, {done} books written")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
