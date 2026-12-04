"""Réutilise les données déjà téléchargées pendant l'audit (évite ~7000 requêtes)."""
import os, sys, json, re
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pmutracker import api
from pmutracker.config import RAW_DIR
SRC = sys.argv[1]
n = 0
for f in os.listdir(SRC):
    m = re.match(r"prog_(\d{8})\.json$", f) or re.match(r"(\d{8})_R(\d+)_C(\d+)_(part|egag|def)\.json$", f)
    if not m: continue
    d = datetime.strptime(m.group(1), "%d%m%Y").date()
    obj = json.load(open(os.path.join(SRC, f), encoding="utf-8"))
    if obj == "FAIL": continue
    name = "programme" if f.startswith("prog_") else f"R{m.group(2)}C{m.group(3)}_{m.group(4)}"
    if not api.has_raw(RAW_DIR, d, name):
        api.save_raw(RAW_DIR, d, name, obj); n += 1
print("fichiers importés:", n)
