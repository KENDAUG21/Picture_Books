"""Inject the shared animation layer (_build/anim.html) into every picture book.

Idempotent: replaces any earlier block between the markers. Run on its own or
from build.py:  python animate.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
START, END = "<!-- pb-anim:start -->", "<!-- pb-anim:end -->"
SKIP = {"The CySA+ Animated Picture Book"}  # has its own hand-made animation engine


def main():
    block = f"{START}\n{(HERE / 'anim.html').read_text(encoding='utf-8').strip()}\n{END}\n"
    done = 0
    for path in sorted(ROOT.glob("*Picture Book.html")):
        if path.stem in SKIP:
            continue
        text = path.read_text(encoding="utf-8")
        if "classList.toggle('on'" not in text:
            print(f"  skipped {path.name}: unknown page script")
            continue
        text = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", text, flags=re.S)
        i = text.rfind("</body>")
        text = text[:i] + block + text[i:] if i >= 0 else text + block
        path.write_text(text, encoding="utf-8")
        done += 1
    print(f"animated {done} books")


if __name__ == "__main__":
    main()
