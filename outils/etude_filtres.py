"""Étude des filtres de sélection (lecture seule).
Même découpage que le réentraînement : 70 % des courses les plus anciennes pour apprendre (calcul Appli + note
Historique), 30 % les plus récentes jamais vues pour mesurer. Ces 30 % sont coupés en deux : période A (exploration)
et période B (contrôle). Un filtre n'est crédible que s'il tient sur les deux.
Mesures pour 1 € par cheval joué : % gagnant, % placé (3 premiers), rendement simple gagnant / simple placé
avec fourchette à 95 % (bootstrap par course).
Résultat (06/12/2026) : seul « Historique n°1 hors des 3 favoris » est positif sur A et B, non prouvé ; suivi dans le
Bilan en 2.0.40, retiré en 2.0.41. Lancer : PYTHONPATH=. python outils/etude_filtres.py"""
import math

import numpy as np

from pmutracker import db, model
from pmutracker.features import COLONNES, FEATURES, FEATURES_HISTORIQUE, VARIABLES_CORDE, VARIABLES_SEXE

MOUV = COLONNES.index("mouvement_cote")
BAISSE30 = math.log(1 / 0.7)

with db.session() as con:
    samples = model.build_samples(con)
samples.sort(key=lambda s: (s.jour, s.course_id))

lignes = []   # une ligne par course de test : infos utiles aux filtres
for g in model.GROUPES:
    S = [s for s in samples if s.groupe == g]
    cut = int(len(S) * 0.7)
    tr, te = S[:cut], S[cut:]
    # Appli : comme en production (trot adopté, avec la corde) ; ailleurs : chances du marché
    if g == "TROT":
        noms = FEATURES + VARIABLES_CORDE
        cols = [COLONNES.index(f) for f in noms]
        mu, sd = model._standardise(tr, cols)
        b = model.fit(tr, cols, mu, sd)
    hn = FEATURES_HISTORIQUE + (VARIABLES_SEXE if g == "PLAT" else [])
    hc = [COLONNES.index(f) for f in hn]
    hmu, hsd = model._standardise(tr, hc)
    hb = model.fit(tr, hc, hmu, hsd)
    for k, s in enumerate(te):
        pm = (1 / s.cotes) / (1 / s.cotes).sum()
        pa = model._softmax(((s.X[:, cols] - mu) / sd) @ b) if g == "TROT" else pm
        ph = model._softmax(((s.X[:, hc] - hmu) / hsd) @ hb)
        rang = lambda p: {i: r for r, i in enumerate(np.argsort(-p, kind="stable"), 1)}
        lignes.append({"g": g, "per": "A" if k < len(te) / 2 else "B", "s": s, "pm": pm, "pa": pa, "ph": ph,
                       "rf": rang(pm), "ra": rang(pa), "rh": rang(ph), "n": len(s.nums)})

def un(f):
    return lambda L: [i for i in range(L["n"]) if f(L, i)]

def n1(L, cle):
    return [i for i in range(L["n"]) if L[cle][i] == 1]

FILTRES = [
    ("Référence : favori n°1 (toutes courses)", lambda L: n1(L, "rf")),
    ("Référence : Appli n°1 (toutes courses)", lambda L: n1(L, "ra")),
    ("Référence : Historique n°1 (toutes courses)", lambda L: n1(L, "rh")),
    ("1. Triple accord : même cheval n°1 partout", un(lambda L, i: L["rf"][i] == L["ra"][i] == L["rh"][i] == 1)),
    ("1b. Dans les 4 premiers des 3 classements", un(lambda L, i: max(L["rf"][i], L["ra"][i], L["rh"][i]) <= 4)),
    ("1c. Dans les 2 premiers des 3 classements", un(lambda L, i: max(L["rf"][i], L["ra"][i], L["rh"][i]) <= 2)),
    ("2. Désaccord : Historique n°1, hors 3 favoris", un(lambda L, i: L["rh"][i] == 1 and L["rf"][i] >= 4)),
    ("2b. Désaccord : Historique top 2, favori n°5+", un(lambda L, i: L["rh"][i] <= 2 and L["rf"][i] >= 5)),
    ("3. Course lisible : favori ≤ 10 partants et chance ≥ 35 %", un(lambda L, i: L["rf"][i] == 1 and L["n"] <= 10 and L["pm"][i] >= 0.35)),
    ("3b. Favori net : chance ≥ 2 × celle du 2e", un(lambda L, i: L["rf"][i] == 1 and L["pm"][i] >= 2 * sorted(L["pm"])[-2])),
    ("4. Trot seulement : Appli n°1", un(lambda L, i: L["g"] == "TROT" and L["ra"][i] == 1)),
    ("4b. Trot : Sous-coté (chance × cote ≥ 1,15)", un(lambda L, i: L["g"] == "TROT" and L["pa"][i] >= 0.05 and L["pa"][i] * L["s"].cotes[i] >= 1.15)),
    ("5. Cumul : cote ≥ 8, en baisse ≥ 30 %, Historique top 3", un(lambda L, i: L["s"].cotes[i] >= 8 and L["s"].X[i, MOUV] >= BAISSE30 and L["rh"][i] <= 3)),
    ("5b. Cote ≥ 8 en baisse ≥ 30 % (seule)", un(lambda L, i: L["s"].cotes[i] >= 8 and L["s"].X[i, MOUV] >= BAISSE30)),
    ("6. Triple accord + course lisible", un(lambda L, i: L["rf"][i] == L["ra"][i] == L["rh"][i] == 1 and L["n"] <= 10 and L["pm"][i] >= 0.35)),
]

rng = np.random.default_rng(0)

def mesure(sel, per):
    """sel : liste (ligne, indices). Renvoie dict de mesures."""
    C = [(L, idx) for L, idx in sel if idx and (per == "AB" or L["per"] == per)]
    if not C:
        return None
    mises, gag, pla, rsg, msp, rsp = [], 0, 0, [], [], []
    nb = 0
    for L, idx in C:
        s = L["s"]
        nb += len(idx)
        gag += sum(i == s.gagnant for i in idx)
        pla += sum(s.nums[i] in s.top3 for i in idx)
        mises.append(len(idx))
        rsg.append(sum(s.sg.get(s.nums[i], 0.0) for i in idx) if s.sg else np.nan)
        if s.sp:
            msp.append(len(idx)); rsp.append(sum(s.sp.get(s.nums[i], 0.0) for i in idx))
        else:
            msp.append(0); rsp.append(0.0)
    m, r = np.array(mises, float), np.array(rsg)
    ok = ~np.isnan(r)
    m2, r2 = m[ok], r[ok]
    msp, rsp = np.array(msp, float), np.array(rsp)
    def ic(mm, rr):
        if mm.sum() == 0:
            return None, None, None
        val = rr.sum() / mm.sum() - 1
        bs = []
        for _ in range(2000):
            j = rng.integers(0, len(mm), len(mm))
            if mm[j].sum():
                bs.append(rr[j].sum() / mm[j].sum() - 1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        return val, lo, hi
    return {"courses": len(C), "chevaux": nb, "gagnant": gag / nb, "place": pla / nb,
            "sg": ic(m2, r2), "sp": ic(msp, rsp)}

tot = {p: sum(1 for L in lignes if p == "AB" or L["per"] == p) for p in ("A", "B", "AB")}
debut = {p: min(L["s"].jour for L in lignes if L["per"] == p) for p in "AB"}
fin = {p: max(L["s"].jour for L in lignes if L["per"] == p) for p in "AB"}
print(f"Courses de test : {tot['AB']}  (A {debut['A']}→{fin['A']} : {tot['A']} ; B {debut['B']}→{fin['B']} : {tot['B']})")
pc = lambda x: "—" if x is None else f"{100 * x:+.1f}"
for nom, f in FILTRES:
    sel = [(L, f(L)) for L in lignes]
    print("\n" + nom)
    for per in ("A", "B", "AB"):
        r = mesure(sel, per)
        if not r:
            print(f"  {per}: aucun"); continue
        sg, sp = r["sg"], r["sp"]
        print(f"  {per:2}: {r['courses']:5} courses ({100 * r['courses'] / tot[per]:4.1f} %) {r['chevaux']:5} chevaux | "
              f"gagnant {100 * r['gagnant']:4.1f} % placé {100 * r['place']:4.1f} % | "
              f"rend. SG {pc(sg[0])} % [{pc(sg[1])} ; {pc(sg[2])}] | SP {pc(sp[0])} % [{pc(sp[1])} ; {pc(sp[2])}]")
