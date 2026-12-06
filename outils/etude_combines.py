"""Étude des paris combinés (Quinté+, Quarté+, Tiercé, Multi, Mini Multi, Super 4, Trio, 2 sur 4) — lecture seule. Rapports officiels (rapports_detail, pour 1 €), arrivées complètes.
Partie 1 (toute l'année, favoris) : couverture nécessaire et rendement des formules par taille.
Partie 2 (30 % récentes jamais vues) : ordre favoris / Appli / Historique / mélanges.
Partie 3 (toute l'année, favoris) : filtres de course pour Multi et Quinté.
Rendement = gains / mises - 1, 1 € par combinaison ; fourchette 95 % par bootstrap sur les courses ;
A = 1re moitié de la période, B = 2e moitié.
Partie 5 : part du plus gros rapport dans les résultats du Quinté (loterie).
Résultats (06/12/2026) : docs/BASE_DE_CONNAISSANCES.md, « Jeux combinés ». Lancer : PYTHONPATH=. python outils/etude_combines.py"""
import json
from collections import defaultdict

import numpy as np

from pmutracker import db, model, suivi
from pmutracker.features import COLONNES, FEATURES, FEATURES_HISTORIQUE, VARIABLES_CORDE, VARIABLES_SEXE

rng = np.random.default_rng(0)

with db.session() as con:
    samples = model.build_samples(con)
    info = {r["course_id"]: dict(r) for r in con.execute(
        "SELECT course_id, jour, arrivee, quinte, nb_partants, discipline FROM courses WHERE arrivee_definitive=1")}
    raps = defaultdict(list)
    for r in con.execute("SELECT * FROM rapports_detail"):
        raps[r["course_id"]].append(dict(r))
samples.sort(key=lambda s: (s.jour, s.course_id))

# ---------------------------------------------------------------- probabilités (test) et classements
L = []
for g in model.GROUPES:
    S = [s for s in samples if s.groupe == g]
    cut = int(len(S) * 0.7)
    tr = S[:cut]
    if g == "TROT":
        cols = [COLONNES.index(f) for f in FEATURES + VARIABLES_CORDE]
        mu, sd = model._standardise(tr, cols)
        b = model.fit(tr, cols, mu, sd)
    hc = [COLONNES.index(f) for f in FEATURES_HISTORIQUE + (VARIABLES_SEXE if g == "PLAT" else [])]
    hmu, hsd = model._standardise(tr, hc)
    hb = model.fit(tr, hc, hmu, hsd)
    for k, s in enumerate(S):
        i = info.get(s.course_id)
        if not i or not raps.get(s.course_id):
            continue
        arr = json.loads(i["arrivee"] or "[]")
        pm = (1 / s.cotes) / (1 / s.cotes).sum()
        test = k >= cut
        d = {"s": s, "g": g, "jour": s.jour, "arr": arr, "quinte": bool(i["quinte"]), "n": len(s.nums), "pm": pm,
             "test": test, "fav": [s.nums[j] for j in np.lexsort((s.nums, s.cotes))]}
        if test:
            pa = model._softmax(((s.X[:, cols] - mu) / sd) @ b) if g == "TROT" else pm
            ph = model._softmax(((s.X[:, hc] - hmu) / hsd) @ hb)
            d["app"] = [s.nums[j] for j in np.argsort(-pa, kind="stable")]
            d["his"] = [s.nums[j] for j in np.argsort(-ph, kind="stable")]
        L.append(d)

def periode(LL):
    jours = sorted({d["jour"] for d in LL})
    mid = jours[len(jours) // 2]
    return [d for d in LL if d["jour"] < mid], [d for d in LL if d["jour"] >= mid]

def mesure(LL, type_pari, choix):
    mises, gains = [], []
    for d in LL:
        nums = choix(d)
        if not nums:
            continue
        e = suivi.evaluer(type_pari, nums, raps[d["s"].course_id])
        if e is None:
            continue
        mises.append(e["mise"]); gains.append(e["gain"])
    if not mises:
        return None
    m, gg = np.array(mises), np.array(gains)
    bs = []
    for _ in range(1500):
        j = rng.integers(0, len(m), len(m))
        bs.append(gg[j].sum() / m[j].sum() - 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"n": len(m), "touche": float(np.mean(gg > 0)), "rend": gg.sum() / m.sum() - 1, "lo": lo, "hi": hi,
            "mise": m.mean(), "gain_median_si_touche": float(np.median(gg[gg > 0])) if (gg > 0).any() else 0.0}

def ligne(nom, LL, type_pari, choix, ab=True):
    r = mesure(LL, type_pari, choix)
    if not r:
        print(f"  {nom:52} —"); return
    txt = (f"  {nom:52} {r['n']:5} c. | mise {r['mise']:5.1f} € | touché {100*r['touche']:5.1f} % | "
           f"gain médian {r['gain_median_si_touche']:7.1f} € | rend. {100*r['rend']:+6.1f} % [{100*r['lo']:+.0f} ; {100*r['hi']:+.0f}]")
    if ab:
        A, B = periode(LL)
        ra, rb = mesure(A, type_pari, choix), mesure(B, type_pari, choix)
        txt += f" | A {100*ra['rend']:+.0f} % B {100*rb['rend']:+.0f} %" if ra and rb else ""
    print(txt)

TOUT = L
TEST = [d for d in L if d["test"]]
QUINTES = [d for d in L if d["quinte"]]
print(f"Courses avec rapports : {len(TOUT)} (année) ; jamais vues : {len(TEST)} ; Quinté+ : {len(QUINTES)} "
      f"(dont jamais vues {sum(d['test'] for d in QUINTES)})")

# ---------------------------------------------------------------- 1. couverture nécessaire
print("\n=== 1. Combien de favoris faut-il pour couvrir l'arrivée ? (rang de cote du plus mal coté des N premiers)")
for N, LL, nom in ((3, TOUT, "3 premiers, toutes courses"), (4, TOUT, "4 premiers, toutes courses"),
                   (4, QUINTES, "4 premiers, Quinté+"), (5, QUINTES, "5 premiers, Quinté+")):
    rangs = []
    for d in LL:
        if len(d["arr"]) < N:
            continue
        pos = {n: i + 1 for i, n in enumerate(d["fav"])}
        rangs.append(max(pos.get(n, 99) for n in d["arr"][:N]))
    rangs = np.array(rangs)
    print(f"  {nom:28} ({len(rangs)} c.) : couverts par les " +
          " · ".join(f"{k} fav. {100*np.mean(rangs <= k):4.1f} %" for k in (N, N + 1, N + 2, N + 3, 8, 10, 12)))

# ---------------------------------------------------------------- 2. formules par taille (favoris, toute l'année)
print("\n=== 2. Favoris, toute l'année : formule et taille")
F = lambda k: (lambda d: d["fav"][:k] if d["n"] >= k else None)
for t, tailles, LL in (("SIMPLE_PLACE", (1,), TOUT), ("COUPLE_PLACE", (2,), TOUT), ("DEUX_SUR_QUATRE", (2, 3, 4), TOUT),
                       ("TRIO", (3, 4, 5), TOUT), ("SUPER_QUATRE", (4,), TOUT), ("MINI_MULTI", (4, 5, 6), TOUT),
                       ("MULTI", (4, 5, 6, 7), TOUT), ("TIERCE", (3, 4, 5, 6), QUINTES), ("QUARTE_PLUS", (4, 5, 6, 7), QUINTES),
                       ("QUINTE_PLUS", (5, 6, 7, 8), QUINTES), ("MULTI", (4, 5, 6, 7), QUINTES)):
    for k in tailles:
        ligne(f"{t} {k} favoris" + (" (courses Quinté)" if LL is QUINTES else ""), LL, t, F(k))

# ---------------------------------------------------------------- 3. ordre des chevaux (courses jamais vues)
print("\n=== 3. Courses jamais vues : favoris / Appli / Historique / mélanges")
def melange(bases_src, k_bases, reste_src):
    def f(d, k):
        if d["n"] < k:
            return None
        sel = d[bases_src][:k_bases]
        for x in d[reste_src]:
            if len(sel) >= k:
                break
            if x not in sel:
                sel.append(x)
        return sel
    return f
def delaisse(k_fav, k_hist):
    """k_fav favoris + les k_hist meilleurs de l'Historique hors de ces favoris."""
    def f(d, k):
        if d["n"] < k:
            return None
        sel = d["fav"][:k_fav]
        for x in d["his"]:
            if len(sel) >= k_fav + k_hist:
                break
            if x not in sel:
                sel.append(x)
        return sel
    return f
SOURCES = [("favoris", lambda d, k: d["fav"][:k] if d["n"] >= k else None),
           ("Appli", lambda d, k: d["app"][:k] if d["n"] >= k else None),
           ("Historique", lambda d, k: d["his"][:k] if d["n"] >= k else None),
           ("2 favoris + Historique", melange("fav", 2, "his")),
           ("3 favoris + Historique", melange("fav", 3, "his"))]
QT = [d for d in TEST if d["quinte"]]
for t, k, LL in (("TRIO", 4, TEST), ("DEUX_SUR_QUATRE", 3, TEST), ("SUPER_QUATRE", 4, TEST), ("MINI_MULTI", 5, TEST),
                 ("MULTI", 5, TEST), ("MULTI", 6, TEST), ("MULTI", 7, TEST), ("TIERCE", 5, QT), ("QUARTE_PLUS", 6, QT),
                 ("QUINTE_PLUS", 7, QT), ("QUINTE_PLUS", 8, QT)):
    print(f" {t} en {k}" + (" (Quinté, peu de courses)" if LL is QT else ""))
    for nom, f in SOURCES:
        ligne(nom, LL, t, (lambda f: lambda d: f(d, k))(f))
    if k >= 5:
        for kf in (k - 1, k - 2):
            ligne(f"{kf} favoris + {k - kf} délaissés au mérite", LL, t, (lambda f: lambda d: f(d, k))(delaisse(kf, k - kf)))

# ---------------------------------------------------------------- 4. filtres de course (favoris, toute l'année)
print("\n=== 4. Favoris, toute l'année : Multi / Mini Multi / Trio selon le type de course")
FILTRES = [("toutes", lambda d: True),
           ("≤ 10 partants", lambda d: d["n"] <= 10), ("11-13 partants", lambda d: 11 <= d["n"] <= 13),
           ("≥ 14 partants", lambda d: d["n"] >= 14),
           ("favori net (chance ≥ 35 %)", lambda d: d["pm"].max() >= 0.35),
           ("course ouverte (favori < 20 %)", lambda d: d["pm"].max() < 0.20),
           ("4 favoris ≥ 60 % des chances", lambda d: np.sort(d["pm"])[-4:].sum() >= 0.60),
           ("TROT", lambda d: d["g"] == "TROT"), ("PLAT", lambda d: d["g"] == "PLAT"), ("OBSTACLE", lambda d: d["g"] == "OBSTACLE"),
           ("Quinté+", lambda d: d["quinte"])]
for t, k in (("MULTI", 5), ("MULTI", 6), ("MINI_MULTI", 5), ("TRIO", 4)):
    print(f" {t} en {k}")
    for nom, f in FILTRES:
        ligne(nom, [d for d in TOUT if f(d)], t, F(k))

# ---------------------------------------------------------------- 5. le poids d'un seul gros coup
print()
print("=== 5. Rendement avec et sans le plus gros rapport")
def gros_coup(LL, t, choix, nom):
    res = []
    for d in LL:
        nums = choix(d)
        e = suivi.evaluer(t, nums, raps[d["s"].course_id]) if nums else None
        if e:
            res.append((e["gain"], e["mise"], d["jour"], e["niveau"]))
    if not res:
        return
    tm, tg = sum(m for _, m, _, _ in res), sum(g for g, _, _, _ in res)
    top = sorted(res, reverse=True)[:3]
    print(f"  {nom:40} {len(res):5} c. rend. {100*(tg/tm-1):+7.0f} % ; sans le plus gros {100*((tg-top[0][0])/tm-1):+5.0f} % ; "
          + " ; ".join(f"{g:.0f} € ({j}, {n})" for g, _, j, n in top))
gros_coup(QUINTES, "QUINTE_PLUS", lambda d: d["fav"][:8], "Quinté 8 favoris (année)")
gros_coup(QT, "QUINTE_PLUS", lambda d: d["his"][:7], "Quinté 7 Historique (jamais vues)")
gros_coup(QT, "QUARTE_PLUS", lambda d: d["his"][:6], "Quarté 6 Historique (jamais vues)")
gros_coup(QT, "TIERCE", lambda d: d["fav"][:3] + [x for x in d["his"] if x not in d["fav"][:3]][:2], "Tiercé 3 fav. + 2 Historique")
gros_coup(TEST, "MULTI", lambda d: d["his"][:5] if d["n"] >= 5 else None, "Multi en 5 Historique (jamais vues)")
gros_coup(TEST, "MULTI", lambda d: d["app"][:6] if d["n"] >= 6 else None, "Multi en 6 Appli (jamais vues)")
