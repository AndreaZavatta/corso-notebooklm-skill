"""Print the inner HTML of the <div> with the given id (default xwikicontent: an XWiki page body without its chrome).

usage: python3 -I contenuto_pagina.py PAGINA.html [ID_DIV] | html2text -b 0 --unicode-snob --ignore-images
"""
import sys
from html.parser import HTMLParser

class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=False); s.depth = 0; s.start = s.end = None
    def handle_starttag(s, tag, attrs):
        if s.end is None and tag == "div":
            if s.depth: s.depth += 1
            elif dict(attrs).get("id") == DIV_ID: s.depth = 1; s.start = s.abspos()
    def handle_endtag(s, tag):
        if s.depth and tag == "div":
            s.depth -= 1
            if not s.depth: s.end = s.abspos()
    def abspos(s):
        line, col = s.getpos(); return sum(map(len, s.lines[:line - 1])) + col

DIV_ID = sys.argv[2] if len(sys.argv) > 2 else "xwikicontent"
t = open(sys.argv[1], encoding="utf-8").read()
p = P(); p.lines = t.splitlines(keepends=True); p.feed(t)
assert p.start is not None and p.end is not None, f"div id={DIV_ID} not found"
print(t[p.start:p.end])
