"""Insert extra spreads into a cert fragment.

usage: python add_spreads.py "<fragment stem>" <additions.html>

The additions file holds chunks separated by lines like `<!-- AFTER:monitor -->`;
each chunk is inserted right after the spread with that id. Chunks whose first
section id already exists in the fragment are skipped, so re-running is safe.
"""
import pathlib
import re
import sys

frag = pathlib.Path(__file__).parent / "certs" / f"{sys.argv[1]}.html"
text = frag.read_text(encoding="utf-8")
adds = pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")

for after, chunk in re.findall(r"<!-- AFTER:(\S+) -->\n(.*?)(?=<!-- AFTER:|\Z)", adds, re.S):
    chunk = chunk.strip()
    new_id = re.search(r'<section[^>]* id="([^"]+)"', chunk).group(1)
    if f'id="{new_id}"' in text:
        print(f"  skip {new_id} (exists)")
        continue
    m = re.search(rf'<section[^>]* id="{re.escape(after)}"', text)
    if not m:
        sys.exit(f"no spread {after!r} in {frag.name}")
    end = text.index("</section>", m.end()) + len("</section>")
    text = text[:end] + "\n\n" + chunk + "\n" + text[end:]
    print(f"  added {new_id} after {after}")

frag.write_text(text, encoding="utf-8")
