"""Audit en lecture seule : niches des jeux simples et fiabilité des calculs.
- Cotes finales (connues seulement au départ) contre cotes du matin (connues bien avant) pour choisir le favori.
- Signaux « gagnants » des études (déferrage, corde, vitesse, cote en baisse) : rendement réel simple gagnant / placé.
- Taille d'échantillon nécessaire pour prouver un petit avantage.
A = 1re moitié de l'année, B = 2e moitié. Fourchette 95 % par bootstrap.
- Partie 4 : solidité du nouveau déferrage (sans les plus gros rapports, par cote, par trimestre).
Résultats (06/12/2026) : docs/BASE_DE_CONNAISSANCES.md, « Fiabilité des calculs et niches des jeux simples ».
Lancer : PYTHONPATH=. python outils/etude_fiabilite_niches.py"""
import math
from collections import defaultdict

import numpy as np

from pmutracker import db, model
from pmutracker.features import COLONNES

C = {n: COLONNES.index(n) for n in ("mouvement_cote", "def_jour_j", "regarni", "ca_4_6", "v_rang", "v_sans", "avis_pos")}
BAISSE30 = math.log(1 / 0.7)
rng = np.random.default_rng(1)

with db.session() as con:
    S = model.build_samples(con)
    snaps = con.execute("SELECT COUNT(DISTINCT course_id) FROM cotes_snapshots").fetchone()[0]
S.sort(key=lambda s: (s.jour, s.course_id))
jours = sorted({s.jour for s in S})
MID = jours[len(jours) // 2]
print(f"{len(S)} courses ({jours[0]} → {jours[-1]}), coupure A/B au {MID}. Courses avec cotes à 3 min (instantanés) : {snaps}")

def paris(filtre, choix):
    """Liste (jour, gain SG, gain SP ou None) pour 1 € par cheval choisi."""
    out = []
    for s in S:
        if not filtre(s) or not s.sg:
            continue
        for i in choix(s):
            n = s.nums[i]
            sp = s.sp.get(n, 0.0) if s.sp else None
            out.append((s.jour, s.sg.get(n, 0.0), sp))
    return out

def stats(g):
    g = np.asarray(g, float)
    if len(g) < 30:
        return None
    bs = [g[rng.integers(0, len(g), len(g))].mean() - 1 for _ in range(1000)]
    return len(g), g.mean() - 1, *np.percentile(bs, [2.5, 97.5]), float(np.mean(g > 0)), g.std()

def montre(nom, filtre, choix):
    P = paris(filtre, choix)
    txt = f"  {nom:58}"
    for k, lab in ((1, "SG"), (2, "SP")):
        vals = [p[k] for p in P if p[k] is not None]
        r = stats(vals)
        if not r:
            txt += f" | {lab} —"; continue
        a = stats([p[k] for p in P if p[k] is not None and p[0] < MID])
        b = stats([p[k] for p in P if p[k] is not None and p[0] >= MID])
        txt += (f" | {lab} {r[0]:6} p. {100*r[4]:4.1f} % touché {100*r[1]:+6.1f} % [{100*r[2]:+.0f} ; {100*r[3]:+.0f}]"
                f" A {100*a[1]:+.0f} B {100*b[1]:+.0f}" if a and b else "")
    print(txt)

fav_fin = lambda s: [int(np.lexsort((s.nums, s.cotes))[0])]
matin = lambda s: s.cotes * np.exp(s.X[:, C["mouvement_cote"]])
fav_mat = lambda s: [int(np.lexsort((s.nums, matin(s)))[0])]
trot = lambda s: s.groupe == "TROT"
tout = lambda s: True

print("\n=== 1. Biais des cotes finales : le favori choisi au départ (cotes finales) ou le matin")
for nom, f in (("toutes", tout), ("trot", trot), ("plat", lambda s: s.groupe == "PLAT")):
    same = np.mean([fav_fin(s) == fav_mat(s) for s in S if f(s)])
    print(f" {nom} : même favori le matin et au départ dans {100*same:.0f} % des courses")
    montre(f"favori au DÉPART ({nom})", f, fav_fin)
    montre(f"favori du MATIN ({nom})", f, fav_mat)

print("\n=== 2. Signaux des études, joués seuls (1 € par cheval)")
sig = lambda col, cond=lambda s, i: True: (lambda s: [i for i in range(len(s.nums)) if s.X[i, C[col]] == 1 and cond(s, i)])
montre("Nouveau déferrage, entraîneur qui déferre peu (trot)", trot, sig("def_jour_j"))
montre("  … et cote ≤ 15", trot, sig("def_jour_j", lambda s, i: s.cotes[i] <= 15))
montre("Regarni (contre-exemple, surjoué)", trot, sig("regarni"))
montre("Corde 4 à 6 derrière l'autostart", trot, sig("ca_4_6"))
montre("  … et cote ≤ 10", trot, sig("ca_4_6", lambda s, i: s.cotes[i] <= 10))
montre("Le plus rapide du lot (trot, réduction km)", trot,
       lambda s: [i for i in range(len(s.nums)) if s.X[i, C["v_rang"]] == 0 and s.X[i, C["v_sans"]] == 0])
montre("  … et cote ≥ 8 (outsider)", trot,
       lambda s: [i for i in range(len(s.nums)) if s.X[i, C["v_rang"]] == 0 and s.X[i, C["v_sans"]] == 0 and s.cotes[i] >= 8])
montre("Cote en baisse ≥ 30 % depuis le matin, cote ≤ 10", tout,
       lambda s: [i for i in range(len(s.nums)) if s.X[i, C["mouvement_cote"]] >= BAISSE30 and s.cotes[i] <= 10])
montre("Corde 4-6 + nouveau déferrage", trot,
       lambda s: [i for i in range(len(s.nums)) if s.X[i, C["ca_4_6"]] == 1 and s.X[i, C["def_jour_j"]] == 1])
montre("Favori au départ, avis PMU positif", tout,
       lambda s: [i for i in fav_fin(s) if s.X[i, C["avis_pos"]] == 1])

print("\n=== 3. Combien de paris pour prouver un avantage ? (fourchette 95 % de ± x points)")
for lab, k in (("simple placé favori", 2), ("simple gagnant favori", 1), ("simple gagnant outsider cote 10-20", 1)):
    if "outsider" in lab:
        P = paris(tout, lambda s: [i for i in range(len(s.nums)) if 10 <= s.cotes[i] <= 20])
    else:
        P = paris(tout, fav_fin)
    sd = np.std([p[k] for p in P if p[k] is not None])
    print(f"  {lab:38} écart-type {sd:4.2f} → ±2 pts : {int((1.96*sd/0.02)**2):7} paris ; ±5 pts : {int((1.96*sd/0.05)**2):6} paris")

# ---------------------------------------------------------------- 4. solidité du nouveau déferrage
print()
print("=== 4. Nouveau déferrage chez un entraîneur qui déferre peu (trot) : solidité")
P = []
for s in S:
    if s.groupe != "TROT" or not s.sg:
        continue
    for i, n in enumerate(s.nums):
        if s.X[i, C["def_jour_j"]] == 1:
            P.append({"jour": s.jour, "cote": float(s.cotes[i]), "sg": s.sg.get(n, 0.0), "sp": s.sp.get(n, 0.0) if s.sp else None,
                      "p": float((1 / s.cotes[i]) / (1 / s.cotes).sum())})
sg = np.array([p["sg"] for p in P])
print(f"  {len(P)} chevaux ; rendement simple gagnant {100*(sg.mean()-1):+.1f} %")
gros = np.sort(sg)[::-1]
for k in (1, 3, 5, 10):
    print(f"  sans les {k:2} plus gros rapports : {100*((sg.sum()-gros[:k].sum())/len(sg)-1):+.1f} %")
att = sum(p["p"] for p in P)
print(f"  victoires : {int((sg > 0).sum())} pour {att:.0f} attendues d'après les cotes (×{(sg > 0).sum()/att:.2f})")
for lo, hi in ((1, 5), (5, 10), (10, 15), (15, 30), (30, 999)):
    q = [p for p in P if lo <= p["cote"] < hi]
    if q:
        g = np.array([p["sg"] for p in q]); sp = np.array([p["sp"] for p in q if p["sp"] is not None])
        print(f"  cote {lo:>2}-{hi:<3} {len(q):4} ch. gagnant {100*np.mean(g>0):4.1f} % SG {100*(g.mean()-1):+6.1f} %  SP {100*(sp.mean()-1):+6.1f} %")
tri = defaultdict(list)
for p in P:
    tri[p["jour"][:4] + "-T" + str((int(p["jour"][5:7]) - 1) // 3 + 1)].append(p["sg"])
for k in sorted(tri):
    g = np.array(tri[k])
    print(f"  {k} {len(g):4} ch. gagnés {int((g > 0).sum()):3}  SG {100*(g.mean()-1):+6.1f} %")
