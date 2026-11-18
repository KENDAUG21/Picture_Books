"""Add deep-dive / extra-practice chapter ids to a cert outline.
usage: python link_dd.py "<stem>"  -- for each part '| ids |', append 'id-dd' when that spread exists,
and add quiz2/cheat to the part that links quiz."""
import pathlib, re, sys
root = pathlib.Path(__file__).parent
stem = sys.argv[1]
book = (root.parent / f"{stem}.html").read_text(encoding="utf-8") if (root.parent / f"{stem}.html").exists() else ""
frag = (root / "certs" / f"{stem}.html").read_text(encoding="utf-8")
have = set(re.findall(r'<section[^>]* id="([^"]+)"', frag))
p = root / "toc" / f"{stem}.txt"
out = []
for line in p.read_text(encoding="utf-8").splitlines():
    if line.startswith("## "):
        parts = [x.strip() for x in line[3:].split("|")]
        ids = [i.strip() for i in parts[2].split(",")]
        extra = []
        for i in ids:
            for cand in (f"{i}-dd",) + (("quiz2", "cheat") if i == "quiz" else ()):
                if cand in have and cand not in ids and cand not in extra:
                    extra.append(cand)
        parts[2] = ",".join(ids + extra)
        line = "## " + " | ".join(parts)
    out.append(line)
p.write_text("\n".join(out) + "\n", encoding="utf-8")
