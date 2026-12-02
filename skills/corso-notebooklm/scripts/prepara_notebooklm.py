"""Turn raw transcripts into NotebookLM sources: fix misheard names and terms, add a header per lecture
(course, lecturer, topic, slides, who's who) and give each file a readable name.

usage: python3 -I prepara_notebooklm.py CORSO.json TRANSCRIPTS_DIR OUT_DIR
The raw transcripts are left untouched. CORSO.json (see references/corso-esempio.json):
  corso       first header line: course, academic year, university
  chi_e_chi   who speaks in the recordings and their role
  docenti     {"KEY": "Name, role"} referenced by each lecture
  correzioni  [[regex, replacement], ...] applied in order; list only fixes checked in context
  lezioni     {"<transcript file name without .txt>": {"nome": output file name without .txt, "docente": KEY,
               "argomento": topic, "slide": names of the matching slide sources}}
Every transcript must have an entry in "lezioni", so a missing one fails loudly instead of being uploaded bare.
"""
import json
import re
import sys
from pathlib import Path

HEADER = """{corso}
Registrazione: {registrazione}
Docente: {docente}
Argomento (dedotto dalla trascrizione): {argomento}
Slide di riferimento (fonti di questo notebook): {slide}
Chi è chi: {chi_e_chi} Le domande e gli interventi degli studenti non sono separati dalla voce del docente.
Nota: trascrizione automatica (Whisper large-v3); [mm:ss] indica il minuto della registrazione. I nomi ricorrenti sono stati corretti; possono restare errori su termini tecnici e nomi propri.
----------------------------------------------------------------------

"""


def fix(text: str, rules: list) -> tuple[str, int]:
    n = 0
    for pattern, repl in rules:
        text, k = re.subn(pattern, repl, text)
        n += k
    return text, n


def build(cfg: dict, stem: str, body: str) -> tuple[str, str, int]:
    lez = cfg["lezioni"][stem]
    body, n = fix(body, cfg["correzioni"])
    head = HEADER.format(corso=cfg["corso"], registrazione=stem, docente=cfg["docenti"][lez["docente"]],
                         argomento=lez["argomento"], slide=lez.get("slide") or "nessuna", chi_e_chi=cfg["chi_e_chi"])
    return lez["nome"] + ".txt", head + body, n


def demo() -> None:
    cfg = {"corso": "Corso X, A.A. 2024/2025", "chi_e_chi": "Mario Rossi insegna.", "docenti": {"R": "Mario Rossi"},
           "correzioni": [[r"\bRosi\b", "Rossi"], [r"(?i)\bpaxs\b", "Paxos"]],
           "lezioni": {"L1": {"nome": "Lezione 1 - Rossi - Consenso", "docente": "R", "argomento": "consenso"}}}
    name, text, n = build(cfg, "L1", "[00:00] Professor Rosi explains PAXS.\n")
    assert name == "Lezione 1 - Rossi - Consenso.txt" and n == 2
    assert text.endswith("[00:00] Professor Rossi explains Paxos.\n") and "Slide di riferimento (fonti di questo notebook): nessuna" in text


if __name__ == "__main__":
    demo()
    cfg = json.loads(Path(sys.argv[1]).read_text())
    src, out = Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for t in sorted(src.glob("*.txt")):
        name, text, n = build(cfg, t.stem, t.read_text())
        (out / name).write_text(text)
        total += n
        print(f"{n:3d} correzioni  {name}")
    print(f"{total} correzioni in tutto, file in {out}")
