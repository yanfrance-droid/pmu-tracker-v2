"""Joueur occasionnel : chances d'être gagnant après 10, 30, 100 paris de 1 €, selon le type de pari.
On tire au hasard de vrais paris de l'historique (vrais rapports PMU, cotes du départ). Lecture seule."""
from collections import defaultdict

import numpy as np

from pmutracker import db, suivi

RNG = np.random.default_rng(2026)
SIMS = 20000


def main():
    with db.session() as con:
        place, gagn = defaultdict(dict), defaultdict(dict)
        for r in con.execute("SELECT course_id, type_pari, combinaison, dividende_1e FROM rapports "
                             "WHERE type_pari IN ('SIMPLE_PLACE','E_SIMPLE_PLACE','SIMPLE_GAGNANT','E_SIMPLE_GAGNANT')"):
            try:
                (place if "PLACE" in r[1] else gagn)[r[0]][int(r[2])] = r[3] or 0.0
            except ValueError:
                pass
        raps = defaultdict(list)
        for r in con.execute("SELECT * FROM rapports_detail WHERE type_pari LIKE '%COUPLE_PLACE%'"):
            raps[r["course_id"]].append(dict(r))
        courses = {r["course_id"]: dict(r) for r in con.execute("SELECT * FROM courses WHERE arrivee_definitive")}
        parts = defaultdict(list)
        for r in con.execute("SELECT course_id, num, cote_finale, statut FROM partants WHERE statut IS NOT 'NON_PARTANT'"):
            if r["course_id"] in courses:
                parts[r["course_id"]].append(dict(r))

    paris = defaultdict(list)
    for cid, ps in parts.items():
        if len(ps) < 8 or any(not p["cote_finale"] or p["cote_finale"] <= 1 for p in ps) or cid not in place or cid not in gagn:
            continue
        g = courses[cid].get("groupe")
        tri = sorted(ps, key=lambda p: (p["cote_finale"], p["num"]))
        fav = tri[0]["num"]
        pl, ga = place[cid], gagn[cid]
        paris["Simple placé sur le favori"].append(pl.get(fav, 0.0))
        if g == "TROT":
            paris["Simple placé sur le favori, trot"].append(pl.get(fav, 0.0))
        paris["Simple gagnant sur le favori"].append(ga.get(fav, 0.0))
        out = [p for p in tri if 10 <= p["cote_finale"] < 20]
        if out:
            paris["Simple placé, outsider 10-20 (plus petite cote)"].append(pl.get(out[0]["num"], 0.0))
            paris["Simple gagnant, outsider 10-20 (plus petite cote)"].append(ga.get(out[0]["num"], 0.0))
        toc = [p for p in tri if p["cote_finale"] > 50]
        if toc:
            paris["Simple placé sur un tocard (> 50)"].append(pl.get(toc[RNG.integers(len(toc))]["num"], 0.0))
        ev = suivi.evaluer("COUPLE_PLACE", [tri[0]["num"], tri[1]["num"]], raps.get(cid, []))
        if ev:
            paris["Couplé placé, 2 favoris"].append(ev["gain"])

    pc = lambda x: f"{100 * x:.0f} %"
    print("Pour chaque pari : chances d'être GAGNANT (strictement) après N paris de 1 € ; résultat médian ; "
          "1 fois sur 10 au moins / au plus (en % des mises)\n")
    for nom, g in paris.items():
        g = np.asarray(g)
        print(f"{nom}  —  {len(g)} paris réels · touché {pc(np.mean(g > 0))} · rendement moyen {100 * (g.mean() - 1):+.0f} %")
        for n in (1, 10, 30, 100, 300):
            tir = g[RNG.integers(0, len(g), size=(SIMS, n))].sum(1)
            net = tir / n - 1
            print(f"   {n:>3} paris : gagnant {pc(np.mean(tir > n + 1e-9)):>5} · à égalité ou mieux {pc(np.mean(tir >= n - 1e-9)):>5} · "
                  f"médian {100 * np.median(net):+5.0f} % · 1 fois sur 10 : {100 * np.percentile(net, 10):+5.0f} % ou pire, "
                  f"{100 * np.percentile(net, 90):+5.0f} % ou mieux")
        print()


if __name__ == "__main__":
    main()
