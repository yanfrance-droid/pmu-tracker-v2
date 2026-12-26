"""Simple placé sur le favori des parieurs : % placé et rendement, par discipline et nombre de places payées. Lecture seule."""
from collections import defaultdict
import numpy as np
from pmutracker import db
from pmutracker.arrivees import nb_places_payees
with db.session() as con:
    pl = defaultdict(dict)
    for r in con.execute("SELECT course_id, combinaison, dividende_1e FROM rapports WHERE type_pari IN ('SIMPLE_PLACE','E_SIMPLE_PLACE')"):
        try: pl[r[0]][int(r[1])] = r[2] or 0.0
        except ValueError: pass
    cs = {r["course_id"]: dict(r) for r in con.execute("SELECT course_id, groupe, jour FROM courses WHERE arrivee_definitive")}
    parts, declares = defaultdict(list), defaultdict(int)
    for r in con.execute("SELECT course_id, COUNT(*) FROM partants GROUP BY course_id"):
        declares[r[0]] = r[1]                       # non-partants compris : c'est ce qui fixe les places payées
    for r in con.execute("SELECT course_id, num, cote_finale FROM partants WHERE statut IS NOT 'NON_PARTANT'"):
        parts[r[0]].append((r[2], r[1]))
res = defaultdict(list)
for cid, ps in parts.items():
    if cid not in cs or cid not in pl or len(ps) < 4 or any(not k or k <= 1 for k, _ in ps): continue
    k, fav = min(ps)
    places = nb_places_payees(declares[cid])
    per = "A" if cs[cid]["jour"] < "2026-08-01" else "B"
    for g in (cs[cid]["groupe"], "TOUTES"):
        res[g, places, per].append(pl[cid].get(fav, 0.0))
        res[g, places, "tout"].append(pl[cid].get(fav, 0.0))
for (g, pls, per), v in sorted(res.items()):
    v = np.array(v); print(f"{g:<9} {pls} places {per:<4} {len(v):>6} · placé {100*np.mean(v>0):.0f} % · rendement {100*(v.mean()-1):+.1f} %")
