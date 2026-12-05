"""Étude « délaissés par les parieurs » (jeu hybride) : chevaux bien notés par l'historique seul (sans la cote) mais
peu joués par la foule. Rapportent-ils ?
Sans fuite : la note historique est apprise sur les courses les plus anciennes, puis appliquée à des courses
jamais vues. Période A : apprise sur les 40 % les plus anciennes, appliquée aux 40-70 % ; période B : apprise sur
les 70 % les plus anciennes, appliquée aux 30 % les plus récentes. Lecture seule."""
from collections import defaultdict

import numpy as np

from pmutracker import db, model, suivi
from pmutracker.features import COLONNES, FEATURES_HISTORIQUE

RNG = np.random.default_rng(7)
COLS = [COLONNES.index(f) for f in FEATURES_HISTORIQUE]      # même note historique que l'appli


def ic(g, n=2000):
    g = np.asarray(g)
    idx = RNG.integers(0, len(g), size=(n, len(g)))
    r = g[idx].mean(1) - 1
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def main():
    with db.session() as con:
        samples = model.build_samples(con)
        raps = defaultdict(list)
        for r in con.execute("SELECT * FROM rapports_detail WHERE type_pari LIKE '%COUPLE_PLACE%' OR type_pari LIKE '%COUPLE_GAGNANT%'"):
            raps[r["course_id"]].append(dict(r))
    obs = []          # un cheval par ligne
    for g in model.GROUPES:
        S = [s for s in samples if s.groupe == g]
        n = len(S)
        for per, a, b in (("A", 0.4, 0.7), ("B", 0.7, 1.0)):
            tr, te = S[:int(n * a)], S[int(n * a):int(n * b)]
            mu, sd = model._standardise(tr, COLS)
            coef = model.fit(tr, COLS, mu, sd)
            for s in te:
                p = model._softmax(((s.X[:, COLS] - mu) / sd) @ coef)
                rang_h = {s.nums[i]: r + 1 for r, i in enumerate(np.argsort(-p))}
                ordre_m = np.argsort(s.cotes, kind="stable")
                rang_m = {s.nums[i]: r + 1 for r, i in enumerate(ordre_m)}
                fav = s.nums[ordre_m[0]]
                for i, num in enumerate(s.nums):
                    k = float(s.cotes[i])
                    obs.append({"per": per, "groupe": g, "jour": s.jour, "cid": s.course_id, "num": num, "fav": fav,
                                "rh": rang_h[num], "rm": rang_m[num], "cote": k, "ph": float(p[i]),
                                "sg": (s.sg.get(num) or k) if i == s.gagnant else 0.0,
                                "sp": s.sp.get(num, 0.0) if s.sp else None})
    print(f"{len(obs)} chevaux sur des courses jamais vues · A : {sum(o['per']=='A' for o in obs)} · B : {sum(o['per']=='B' for o in obs)}")
    print(f"   période A : {min(o['jour'] for o in obs if o['per']=='A')} → {max(o['jour'] for o in obs if o['per']=='A')} ; "
          f"B : {min(o['jour'] for o in obs if o['per']=='B')} → {max(o['jour'] for o in obs if o['per']=='B')}")

    regles = {
        "Délaissé (top 3 historique, au-delà du 5e des cotes) — règle de l'appli": lambda o: o["rh"] <= 3 and o["rm"] > 5,
        "N°1 de l'historique, au-delà du 5e des cotes": lambda o: o["rh"] == 1 and o["rm"] > 5,
        "N°1 de l'historique, 4e ou 5e des cotes": lambda o: o["rh"] == 1 and o["rm"] in (4, 5),
        "Top 2 historique, au-delà du 3e des cotes": lambda o: o["rh"] <= 2 and o["rm"] > 3,
        "Top 3 historique, cote 10 à 20": lambda o: o["rh"] <= 3 and 10 <= o["cote"] <= 20,
        "Top 3 historique, cote 20 à 50": lambda o: o["rh"] <= 3 and 20 < o["cote"] <= 50,
        "Témoin : chevaux au-delà du 5e des cotes, hors top 3 historique": lambda o: o["rh"] > 3 and o["rm"] > 5,
        "Témoin : favoris": lambda o: o["rm"] == 1,
    }
    f = lambda x: f"{100 * x:+.0f} %"
    lignes = []
    for nom, regle in regles.items():
        print(f"\n{nom}")
        for grp in (None, "TROT", "PLAT", "OBSTACLE"):
            res = {}
            for per in "AB":
                sel = [o for o in obs if o["per"] == per and regle(o) and (grp is None or o["groupe"] == grp)]
                if len(sel) < 30:
                    continue
                gagn = [o["sg"] for o in sel]
                plc = [o["sp"] for o in sel if o["sp"] is not None]
                attendu = sum(1 / o["cote"] for o in sel) * 0.85      # victoires attendues d'après la cote (prélèvement ≈ 15 %)
                res[per] = (len(sel), sum(o["sg"] > 0 for o in sel), attendu, np.mean(gagn) - 1,
                            (np.mean(plc) - 1) if plc else None, gagn, plc)
            if len(res) == 2:
                a, b = res["A"], res["B"]
                print(f"   {grp or 'toutes':<9} A {a[0]:>5} chevaux · {a[1]:>4} victoires ({a[2]:.0f} attendues) · gagnant {f(a[3]):>6} · placé {f(a[4]) if a[4] is not None else '–':>6}"
                      f"   |   B {b[0]:>5} · {b[1]:>4} ({b[2]:.0f}) · gagnant {f(b[3]):>6} · placé {f(b[4]) if b[4] is not None else '–':>6}")
                for typ, ia, ib, ig in (("gagnant", 3, 3, 5), ("placé", 4, 4, 6)):
                    if a[ia] is not None and b[ib] is not None:
                        lignes.append((nom, grp or "toutes", typ, a[ia], b[ib], ic(a[ig] + b[ig])))

    # combinés : favori + délaissé (règle de l'appli)
    print("\nCouplés « favori + délaissé » (1 € par couplé)")
    for typ in ("COUPLE_PLACE", "COUPLE_GAGNANT"):
        for per in "AB":
            g = []
            for o in obs:
                if o["per"] == per and o["rh"] <= 3 and o["rm"] > 5:
                    ev = suivi.evaluer(typ, [o["fav"], o["num"]], raps.get(o["cid"], []))
                    if ev:
                        g.append(ev["gain"])
            if g:
                print(f"   {typ:<15} [{per}] {len(g):>5} couplés · touchés {100*np.mean([x > 0 for x in g]):.0f} % · rendement {f(np.mean(g) - 1)}")

    tiennent = [l for l in lignes if l[3] > 0 and l[4] > 0 and not l[0].startswith("Témoin")]
    print(f"\nCases (hors témoins) positives sur A et B : {len(tiennent)} ; dont sûres (IC > 0) : {sum(l[5][0] > 0 for l in tiennent)}")
    for l in tiennent:
        print(f"   {l[0]} ({l[1]}, {l[2]}) : A {f(l[3])} · B {f(l[4])} · IC [{f(l[5][0])} ; {f(l[5][1])}]")


if __name__ == "__main__":
    main()
