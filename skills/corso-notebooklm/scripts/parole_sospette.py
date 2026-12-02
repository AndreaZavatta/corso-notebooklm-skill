"""Find the words Whisper most likely got wrong: words missing from a dictionary, most frequent first.

usage: python3 -I parole_sospette.py TRANSCRIPTS_DIR [--dizionario FILE] [--min 1] [--max 400]
Misheard names and terms show up here ("Micini" for Omicini, "Baxos" for Paxos); real technical words too
(middleware, blockchain), so read each candidate in context (grep -o ".{0,60}WORD.{0,40}") before fixing it.
Default dictionary: /usr/share/dict/words, which is English; for lectures in Italian pass an Italian word list
(e.g. /usr/share/hunspell/it_IT.dic) or the candidates will be mostly ordinary Italian words.
"""
import argparse
import re
from collections import Counter
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("dir")
p.add_argument("--dizionario", default="/usr/share/dict/words")
p.add_argument("--min", type=int, default=1, help="lowest count to show")
p.add_argument("--max", type=int, default=400, help="how many candidates to show")
a = p.parse_args()

known = {w.split("/")[0].strip().lower() for w in open(a.dizionario, encoding="utf-8", errors="ignore")}
count = Counter()
for f in Path(a.dir).glob("*.txt"):
    text = re.sub(r"^\[\d+:\d\d\] ?", "", f.read_text(), flags=re.M)
    count.update(w for w in re.findall(r"[^\W\d_]{3,}", text) if w.lower() not in known)
print(" ".join(f"{w}:{n}" for w, n in count.most_common(a.max) if n >= a.min))
