"""Build step for the Picture Book Library.

1. Assembles certification books from fragments in _build/certs/ using the shared
   book shell (styles, pager, page-turn script) taken from The Linux Picture Book.
2. Injects a "Contents" spread -- a detailed mastery map -- into every book, from
   the outline files in _build/toc/.

Re-runnable: everything injected sits between marker comments and is replaced
on each run.  Usage:  python _build/build.py
"""
import html
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / "_build"
TOC_DIR = BUILD / "toc"
CERT_DIR = BUILD / "certs"

LEVELS = ["Foundations", "Core", "Advanced", "Mastery"]
LEVEL_GOAL = {
    "Foundations": "Know the words and the moving parts",
    "Core": "Do the everyday work without help",
    "Advanced": "Handle the hard cases and the 2 a.m. problems",
    "Mastery": "Design, troubleshoot and teach it",
}

MARK = {
    "toc": ("<!-- TOC:BEGIN -->", "<!-- TOC:END -->"),
    "js": ("<!-- TOCJS:BEGIN -->", "<!-- TOCJS:END -->"),
}


def strip_block(text, key):
    a, b = MARK[key]
    return re.sub(re.escape(a) + r".*?" + re.escape(b) + r"\n?", "", text, flags=re.S)


def inline(s):
    """Escape text, then turn `code` into <code> and **bold** into <b>."""
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return s


# ---------------------------------------------------------------- outline parser
def parse_outline(path):
    book = {"parts": [], "intro": "", "capstone": "", "next": [], "how": "", "title": ""}
    part = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("## "):
            bits = [b.strip() for b in line[3:].split("|")]
            level, title = bits[0], bits[1]
            if level not in LEVELS:
                sys.exit(f"{path.name}: unknown level {level!r}")
            chapters = [c.strip() for c in bits[2].split(",") if c.strip()] if len(bits) > 2 else []
            tag = bits[3] if len(bits) > 3 else ""
            part = {"level": level, "title": title, "chapters": chapters, "tag": tag,
                    "why": "", "topics": [], "check": "", "lab": ""}
            book["parts"].append(part)
        elif line.startswith("- "):
            term, _, expl = line[2:].partition("::")
            part["topics"].append((term.strip(), expl.strip()))
        else:
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            if part is not None and key in ("why", "check", "lab"):
                part[key] = val
            elif key == "next":
                book["next"] = [v.strip() for v in val.split(";") if v.strip()]
            elif key in ("title", "intro", "capstone", "how"):
                book[key] = val
            else:
                sys.exit(f"{path.name}: can't parse line: {raw!r}")
    return book


def chapters_of(text):
    """[(id, name)] for every spread after the cover, in page order."""
    found = re.findall(r'<section class="spread[^"]*" id="([^"]+)" data-name="([^"]+)"', text)
    return [(i, html.unescape(n)) for i, n in found if i not in ("cover", "contents")]


# ---------------------------------------------------------------- renderer
TOC_CSS = """<style>
.spread.toc{display:block}
.toc-in{padding:32px 34px;display:flex;flex-direction:column;gap:22px}
.toc-head{display:flex;flex-direction:column;gap:12px}
.toc-how{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:10px;margin:4px 0 0;padding:0;list-style:none;counter-reset:how;max-width:none}
.toc-how li{border:2px solid var(--ink);border-radius:6px;padding:10px 12px;background:var(--paper);font-size:14px;counter-increment:how}
.toc-how li::before{content:"STEP " counter(how);display:block;font:600 11px var(--mono);letter-spacing:.1em;color:var(--coral)}
.toc-stages{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.toc-stage{position:relative;display:flex;flex-direction:column;gap:2px;text-align:left;font:inherit;color:inherit;background:var(--leaf);border:2px solid var(--ink);border-radius:6px;padding:10px 12px 10px 16px;cursor:pointer;box-shadow:3px 3px 0 var(--ink)}
.toc-stage:hover{transform:translate(1px,1px);box-shadow:2px 2px 0 var(--ink)}
.toc-stage:focus-visible,.toc-parts a:focus-visible,.toc-reset:focus-visible{outline:3px solid var(--cobalt);outline-offset:2px}
.toc-stage::before{content:"";position:absolute;left:0;top:0;bottom:0;width:7px;border-radius:4px 0 0 4px;background:var(--lv)}
.toc-stage b{font:800 16px var(--display)} .toc-stage small{font:600 11px var(--mono);letter-spacing:.06em;color:var(--muted);text-transform:uppercase} .toc-stage span{font-size:13px;color:var(--muted);line-height:1.35}
.lv-Foundations{--lv:var(--mint)} .lv-Core{--lv:var(--cobalt)} .lv-Advanced{--lv:var(--marigold)} .lv-Mastery{--lv:var(--plum)}
.toc-progress{display:flex;align-items:center;gap:12px;flex-wrap:wrap;font:600 12px var(--mono);color:var(--muted)}
.toc-progress .bar{flex:1 1 200px;height:12px;border:2px solid var(--ink);border-radius:999px;overflow:hidden;background:var(--paper)}
.toc-progress .bar i{display:block;height:100%;width:0;background:var(--mint);transition:width .3s}
.toc-reset{font:600 12px var(--mono);background:none;color:var(--muted);border:1.5px solid var(--rule);border-radius:999px;padding:3px 10px;cursor:pointer}
.toc-parts{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:16px;max-width:none}
.toc-part{position:relative;border:2px solid var(--ink);border-radius:6px;background:var(--leaf);padding:16px 16px 16px 22px;display:flex;flex-direction:column;gap:9px;scroll-margin-top:16px}
.toc-part::before{content:"";position:absolute;left:0;top:0;bottom:0;width:8px;border-radius:4px 0 0 4px;background:var(--lv)}
.toc-part .top{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font:600 11px var(--mono);letter-spacing:.08em;text-transform:uppercase}
.toc-part .pn{color:var(--ink)} .toc-part .lvn{color:var(--muted)} .toc-part .tag{background:var(--ink);color:var(--leaf);border-radius:3px;padding:1px 6px}
.toc-part .cnt{margin-left:auto;color:var(--muted);font-variant-numeric:tabular-nums}
.toc-part h3{font-size:20px;line-height:1.15;margin:0}
.toc-part .why{font-size:14.5px;color:var(--muted)}
.toc-part .inbook{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font:600 11px var(--mono);color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.toc-part .inbook a{font:500 13px var(--display);letter-spacing:0;text-transform:none;color:var(--cobalt);border:1.5px solid var(--cobalt);border-radius:999px;padding:1px 9px;text-decoration:none}
.toc-part .inbook a:hover{background:var(--cobalt);color:var(--leaf)}
.toc-part .beyond{font:500 12px var(--mono);color:var(--muted);text-transform:none;letter-spacing:0}
.toc-part ul.topics{list-style:none;padding:0;gap:4px;max-width:none}
.toc-part ul.topics label{display:grid;grid-template-columns:20px minmax(0,1fr);gap:8px;align-items:start;font-size:14.5px;line-height:1.45;cursor:pointer;padding:3px 4px;border-radius:4px}
.toc-part ul.topics label:hover{background:var(--paper)}
.toc-part ul.topics input{margin:3px 0 0;width:16px;height:16px;accent-color:var(--mint)}
.toc-part ul.topics input:checked+span{color:var(--muted)} .toc-part ul.topics input:checked+span b{text-decoration:line-through;text-decoration-color:var(--mint);text-decoration-thickness:2px}
.toc-part ul.topics b{font-family:var(--display)}
.toc-part .chk,.toc-part .lab{font-size:14px;border-radius:4px;padding:8px 10px}
.toc-part .chk{background:var(--soft3)} .toc-part .lab{background:var(--soft2)}
.toc-part .chk b,.toc-part .lab b{display:block;font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase}
.toc-foot{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:16px}
.toc-foot>div{border:2px dashed var(--cobalt);border-radius:6px;padding:14px 16px;display:flex;flex-direction:column;gap:8px}
.toc-foot b.h{font:800 13px var(--display);letter-spacing:.06em;text-transform:uppercase;color:var(--cobalt)}
.toc-foot ul{gap:4px}.toc-foot a{color:var(--cobalt)}
@media (max-width:860px){.toc-in{padding:22px 18px}.toc-stages{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>"""

TOC_JS = """<!-- TOCJS:BEGIN -->
<script>
(function(){
  var toc=document.getElementById('contents'); if(!toc) return;
  var first=document.querySelector('.spread'), num=0;
  [].forEach.call(document.querySelectorAll('nav.tabs a'),function(a){
    var p=document.getElementById(a.getAttribute('href').slice(1));
    if(!p||p===first||p.dataset.example) return;
    if(p===toc){a.textContent='\\u2630 Contents';return;}
    a.textContent=(++num)+'. '+a.textContent.replace(/^\\d+\\.\\s*/,'');
  });
  function tab(id){return document.querySelector('nav.tabs a[href="#'+id+'"]');}
  toc.addEventListener('click',function(e){
    var g=e.target.closest('[data-goto]');
    if(g){e.preventDefault();var t=tab(g.dataset.goto);if(t)t.click();return;}
    var s=e.target.closest('[data-stage]');
    if(s){var el=toc.querySelector('.toc-part.lv-'+s.dataset.stage);if(el)el.scrollIntoView({behavior:'smooth',block:'start'});}
  });
  var KEY='pb-toc:'+document.title, boxes=[].slice.call(toc.querySelectorAll('ul.topics input')), saved={};
  try{saved=JSON.parse(localStorage.getItem(KEY)||'{}')||{};}catch(e){}
  function paint(){
    var done=0;
    boxes.forEach(function(b){if(b.checked)done++;});
    toc.querySelector('.toc-progress .bar i').style.width=(boxes.length?100*done/boxes.length:0)+'%';
    toc.querySelector('.toc-progress .n').textContent=done+' of '+boxes.length+' topics mastered';
    [].forEach.call(toc.querySelectorAll('.toc-part'),function(p){
      var bs=p.querySelectorAll('ul.topics input'),d=0;
      [].forEach.call(bs,function(b){if(b.checked)d++;});
      p.querySelector('.cnt').textContent=d+'/'+bs.length;
    });
  }
  boxes.forEach(function(b){
    b.checked=!!saved[b.dataset.k];
    b.addEventListener('change',function(){
      if(b.checked)saved[b.dataset.k]=1;else delete saved[b.dataset.k];
      try{localStorage.setItem(KEY,JSON.stringify(saved));}catch(e){}
      paint();
    });
  });
  toc.querySelector('.toc-reset').onclick=function(){
    if(!confirm('Clear all ticks in this book?'))return;
    saved={};boxes.forEach(function(b){b.checked=false;});
    try{localStorage.removeItem(KEY);}catch(e){}
    paint();
  };
  paint();
})();
</script>
<!-- TOCJS:END -->
"""


def render_toc(book, chapters, library):
    chap_no = {cid: (n + 1, name) for n, (cid, name) in enumerate(chapters)}
    parts = book["parts"]
    total = sum(len(p["topics"]) for p in parts)
    out = [MARK["toc"][0], TOC_CSS,
           '<section class="spread toc" id="contents" data-name="Contents" data-toc="1">',
           '<div class="toc-in">', '<div class="toc-head">',
           '<div class="eyebrow">Table of contents &middot; the mastery map</div>',
           f'<h2>{inline(book["title"])}</h2>',
           f'<p class="lede">{inline(book["intro"])}</p>',
           '<ol class="toc-how">',
           '<li>Work through the parts in order. Each one builds on the one before it.</li>',
           '<li>Read the <b>why</b> line first, then open the linked chapter in this book for the picture.</li>',
           '<li>Tick a topic only when you can explain it out loud, without notes, to a friend.</li>',
           '<li>Before moving on, pass the <b>mastery check</b> and do the <b>hands-on</b> task.</li>',
           '</ol>']
    if book["how"]:
        out.append(f'<p>{inline(book["how"])}</p>')
    out.append("</div>")

    # stage strip
    out.append('<div class="toc-stages" role="list">')
    for lv in LEVELS:
        idx = [n + 1 for n, p in enumerate(parts) if p["level"] == lv]
        if not idx:
            continue
        rng = f"Part {idx[0]}" if len(idx) == 1 else f"Parts {idx[0]}&ndash;{idx[-1]}"
        out.append(f'<button type="button" role="listitem" class="toc-stage lv-{lv}" data-stage="{lv}">'
                   f'<small>{rng}</small><b>{lv}</b><span>{LEVEL_GOAL[lv]}</span></button>')
    out.append("</div>")
    out.append(f'<div class="toc-progress"><div class="bar" role="presentation"><i></i></div>'
               f'<span class="n">0 of {total} topics mastered</span>'
               f'<button type="button" class="toc-reset">reset ticks</button></div>')

    out.append('<ol class="toc-parts">')
    for n, p in enumerate(parts, 1):
        out.append(f'<li class="toc-part lv-{p["level"]}" id="part-{n}">')
        tag = f'<span class="tag">{inline(p["tag"])}</span>' if p["tag"] else ""
        out.append(f'<div class="top"><span class="pn">Part {n}</span><span class="lvn">{p["level"]}</span>{tag}'
                   f'<span class="cnt">0/{len(p["topics"])}</span></div>')
        out.append(f'<h3>{inline(p["title"])}</h3>')
        if p["why"]:
            out.append(f'<p class="why">{inline(p["why"])}</p>')
        links = []
        for cid in p["chapters"]:
            if cid not in chap_no:
                sys.exit(f'{book["_file"]}: part {n} links unknown chapter {cid!r}')
            no, name = chap_no[cid]
            links.append(f'<a href="#{cid}" data-goto="{cid}">Ch {no} &middot; {html.escape(name)}</a>')
        if links:
            out.append('<div class="inbook">In this book ' + "".join(links) + "</div>")
        else:
            out.append('<div class="inbook"><span class="beyond">Beyond this book: study from the topic list and official docs</span></div>')
        out.append('<ul class="topics">')
        for t, (term, expl) in enumerate(p["topics"], 1):
            body = f"<b>{inline(term)}</b>" + (f" &mdash; {inline(expl)}" if expl else "")
            out.append(f'<li><label><input type="checkbox" data-k="{n}.{t}"><span>{body}</span></label></li>')
        out.append("</ul>")
        if p["check"]:
            out.append(f'<p class="chk"><b>Mastery check</b>{inline(p["check"])}</p>')
        if p["lab"]:
            out.append(f'<p class="lab"><b>Hands-on</b>{inline(p["lab"])}</p>')
        out.append("</li>")
    out.append("</ol>")

    out.append('<div class="toc-foot">')
    if book["capstone"]:
        out.append(f'<div><b class="h">Capstone: prove you\'ve mastered it</b><p>{inline(book["capstone"])}</p></div>')
    if book["next"]:
        items = []
        for nb in book["next"]:
            if nb not in library:
                print(f'  WARNING {book["_file"]}: next book not found: {nb!r}')
                continue
            items.append(f'<li><a href="{nb.replace(" ", "%20")}.html">{html.escape(nb)}</a></li>')
        out.append('<div><b class="h">Where to go next in the library</b><ul>' + "".join(items) + "</ul></div>")
    out.append("</div></div></section>")
    out.append(MARK["toc"][1])
    return "\n".join(out) + "\n"


def inject(text, toc_html):
    text = strip_block(strip_block(text, "toc"), "js")
    # insert right after the cover spread
    m = re.search(r'<section class="spread[^"]*" id="cover"', text)
    if not m:
        sys.exit("no cover spread")
    end = text.index("</section>", m.end()) + len("</section>")
    text = text[:end] + "\n\n" + toc_html + text[end:]
    i = text.rindex("</body>")
    return text[:i] + TOC_JS + text[i:]


# ---------------------------------------------------------------- cert books
CERT_CSS = """<style>
.trap{border:2px dashed var(--coral);border-radius:4px;padding:12px 14px;display:flex;flex-direction:column;gap:6px}
.trap b{font-family:var(--display);font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--coral)}
.mem{background:var(--soft2);border-radius:4px;padding:10px 12px;font-size:15px}
.mem b{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;display:block}
.dom{display:flex;flex-direction:column;gap:6px}
.dom div{display:grid;grid-template-columns:minmax(0,1fr) 46px;gap:10px;align-items:center;font-size:14px}
.dom i{display:block;height:10px;border-radius:999px;background:var(--cobalt);margin-top:3px}
.dom span.w{font:600 13px var(--mono);text-align:right}
.spread.wide{display:block}
.wide-in{padding:32px 34px;display:flex;flex-direction:column;gap:16px}
.quiz{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,420px),1fr));gap:14px;max-width:none}
.quiz li{border:2px solid var(--ink);border-radius:6px;padding:14px 16px;display:flex;flex-direction:column;gap:8px;background:var(--leaf)}
.quiz .q{font-weight:600}
.quiz ol{list-style:upper-alpha;padding-left:24px;gap:2px;font-size:15px}
.quiz ol li{display:list-item;border:0;border-radius:0;padding:0;background:none}
.quiz details{border-top:1.5px solid var(--rule);padding-top:8px;font-size:14.5px}
.quiz summary{cursor:pointer;font:600 12px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--cobalt)}
.quiz summary:focus-visible{outline:3px solid var(--cobalt);outline-offset:2px}
.quiz details p{margin-top:6px}
.deep{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,400px),1fr));gap:16px}
.cell{border:2px solid var(--ink);border-radius:6px;padding:16px 18px;display:flex;flex-direction:column;gap:10px;background:var(--leaf);min-width:0}
.cell h3{font:800 17px/1.25 var(--display);margin:0}
.cell ol,.cell ul{padding-left:22px;margin:0;display:flex;flex-direction:column;gap:4px}
.cell table{font-size:14px}
.cell.full{grid-column:1/-1}
.scen{background:var(--soft2);border-radius:6px;padding:14px 16px;display:flex;flex-direction:column;gap:8px}
.scen b.h{font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--cobalt)}
.note{font-size:13px;color:var(--muted)}
@media (max-width:860px){.wide-in{padding:22px 18px}}
</style>
"""


def build_certs():
    shell = (ROOT / "The Linux Picture Book.html").read_text(encoding="utf-8")
    shell = strip_block(strip_block(shell, "toc"), "js")
    nav = '<nav class="tabs" id="tabs" aria-label="Chapters"></nav>\n'
    head = shell[: shell.index(nav) + len(nav)]
    tail = shell[shell.index('<div class="pager">'):]
    made = []
    for frag in sorted(CERT_DIR.glob("*.html")):
        title = frag.stem
        body = frag.read_text(encoding="utf-8")
        n = iter(range(1, 1000))
        body = re.sub(r'(<div class="eyebrow">)Chapter \d+', lambda m: f"{m.group(1)}Chapter {next(n)}", body)
        page = head.replace("<title>The Linux Picture Book</title>", f"<title>{html.escape(title)}</title>")
        page = page.replace(nav, nav + CERT_CSS)
        (ROOT / f"{title}.html").write_text(page + "\n" + body.strip() + "\n\n" + tail, encoding="utf-8")
        made.append(title)
    return made


def main():
    made = build_certs()
    library = {p.stem for p in ROOT.glob("*Picture Book.html")}
    outlines = {p.stem: p for p in TOC_DIR.glob("*.txt")}
    missing = sorted(library - outlines.keys())
    for stem, path in sorted(outlines.items()):
        target = ROOT / f"{stem}.html"
        if not target.exists():
            sys.exit(f"outline {path.name} has no book")
        book = parse_outline(path)
        book["_file"] = path.name
        text = target.read_text(encoding="utf-8")
        target.write_text(inject(text, render_toc(book, chapters_of(text), library)), encoding="utf-8")
        topics = sum(len(p["topics"]) for p in book["parts"])
        words = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen".split()
        first = book["intro"].split(" ")[0].lower()
        if first in words and words.index(first) != len(book["parts"]):
            print(f"  WARNING {path.name}: intro says {first} parts, outline has {len(book['parts'])}")
        print(f"  {stem}: {len(book['parts'])} parts, {topics} topics")
    print(f"built {len(made)} cert books, {len(outlines)} contents pages")
    import animate
    animate.main()
    if missing:
        print("books without an outline yet:", *missing, sep="\n  ")


if __name__ == "__main__":
    main()
