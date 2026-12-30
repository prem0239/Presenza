"""Generate a no-install rehearsal of the QR, register, reports, and AI lab demonstrations."""
import base64
import json
from pathlib import Path
from random import Random
import sys

from ai_engine.vision import assign
from backend.attendance import qr_png


def build(path):
    root = Path(__file__).resolve().parents[1]
    template = (root / "infrastructure" / "presentation.html").read_text(encoding="utf8")
    static = root / "frontend"
    # These numeric codes are a fixed demonstration deck. They cannot open the online service.
    deck = {}
    for n in Random(396).sample(range(10**7, 10**8), 48):
        deck[str(n)] = base64.b64encode(qr_png(str(n))).decode()
    names = ["Learner 01", "Learner 02", "Learner 03"]
    matrix = [[.94,.12,.28],[.83,.11,.05],[.09,.84,.81],[.14,.17,.89],[.21,.46,.28]]
    outcomes = {f"{score}-{gap}": assign(matrix, names, {"threshold":score/100, "margin":gap/100})
                for score in (55,75,85,95) for gap in (2,8,15)}
    data = json.dumps(dict(deck=deck, scores=matrix, results=outcomes),separators=(",",":"))
    template = template.replace("{{DATA}}",data)
    for name in ["mark.svg","style.css","campus.svg"]:
        template = template.replace("{{"+name+"}}", (static/name).read_text(encoding="utf8"))
    path.write_text(template, encoding="utf8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
