"""Recherche de niches : types de courses où jouer systématiquement une sélection (de l'appli ou des favoris)
aurait été rentable, sur des courses que l'appli n'avait jamais vues (reconstitution sans fuite).

Méthode : période A (2/3 les plus anciens) pour chercher, période B (1/3 récent) pour contrôler.
Lecture seule de la base. Sortie : JSON + texte."""
import json
import sys
from collections import defaultdict

import numpy as np

from pmutracker import db, suivi

RNG = np.random.default_rng(1)
MIN_A, MIN_B = 150, 60


def tranche(v, bornes, noms):
    if v is None:
        return None
    for b, n in zip(bornes, noms):
        if v <= b:
            return n
    return noms[-1]


def criteres(c, cote_n1, voyant):
    h = None
    if c["depart_ts"]:
        import time
        h = int(time.strftime("%H", time.localtime(c["depart_ts"] / 1000)))
    return {
        "discipline": c["specialite"] or c["discipline"],
        "groupe": c["groupe"],
        "pays": "France" if (c["pays"] or "FRA").upper().startswith("FR") else "Étranger",
        "partants": tranche(c["nb_partants"], [7, 10, 13], ["≤7", "8-10", "11-13", "14+"]),
        "allocation": tranche(c["allocation"], [10000, 20000, 40000], ["<10k€", "10-20k€", "20-40k€", "40k€+"]),
        "categorie": c["categorie"],
        "quinte": "Quinté+" if c["quinte"] else "pas Quinté+",
        "reunion": "R1" if c["reunion"] == 1 else "R2+",
        "heure": tranche(h, [13, 16, 19], ["matin/midi", "début aprem", "fin aprem", "soir/nuit"]),
        "confiance": voyant,
        "cote_n1": tranche(cote_n1, [2.5, 4.0, 7.0], ["n°1 ≤2,5", "n°1 2,6-4", "n°1 4-7", "n°1 >7"]),
        "hippodrome": c["hippodrome"],
    }


def roi(mises, gains):
    m = sum(mises)
    return (sum(gains) / m - 1) if m else None


def ic_bas(mises, gains, n_boot=1000):
    m, g = np.array(mises), np.array(gains)
    idx = RNG.integers(0, len(m), size=(n_boot, len(m)))
    r = g[idx].sum(1) / m[idx].sum(1) - 1
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def main(sortie):
    with db.session() as con:
        rows = [dict(r) for r in con.execute(
            """SELECT s.*, c.* FROM selections_figees s JOIN courses c USING(course_id)
               WHERE s.source='reconstitue' AND c.arrivee_definitive=1 ORDER BY c.jour, c.depart_ts""")]
        raps = defaultdict(list)
        for r in con.execute("SELECT d.* FROM rapports_detail d JOIN selections_figees s USING(course_id) WHERE s.source='reconstitue'"):
            raps[r["course_id"]].append(dict(r))
        cotes = defaultdict(dict)
        for r in con.execute("SELECT p.course_id, p.num, p.cote_finale FROM partants p JOIN selections_figees s USING(course_id) WHERE s.source='reconstitue'"):
            cotes[r[0]][r[1]] = r[2]
    jours = sorted({r["jour"] for r in rows})
    coupure = jours[int(len(jours) * 2 / 3)]
    print(f"{len(rows)} courses reconstituées du {jours[0]} au {jours[-1]} ; recherche < {coupure} ≤ contrôle")

    # une ligne par (course, pari, stratégie)
    obs = []   # (periode, pari, strategie, criteres, mise, gain)
    for r in rows:
        rp = raps.get(r["course_id"])
        if not rp:
            continue
        sels = json.loads(r["selections"])
        fav = json.loads(r["favoris"])
        n1 = next((s["nums"][0] for s in sels if s["nums"]), None)
        cr = criteres(r, cotes[r["course_id"]].get(n1), r["voyant"])
        per = "A" if r["jour"] < coupure else "B"
        for s in sels:
            for strat, nums in (("appli", s["nums"]), ("favoris", fav[:len(s["nums"])])):
                ev = suivi.evaluer(s["type"], nums, rp)
                if ev:
                    obs.append((per, s["titre"], strat, cr, ev["mise"], ev["gain"]))

    # agrégation : global, 1 critère, groupe × 1 critère
    agg = defaultdict(lambda: {"A": ([], []), "B": ([], [])})
    for per, pari, strat, cr, m, g in obs:
        cles = [("tout",)]
        cles += [(k, v) for k, v in cr.items() if v is not None]
        cles += [("groupe×" + k, cr["groupe"] + " · " + str(v)) for k, v in cr.items()
                 if v is not None and k not in ("groupe", "discipline", "hippodrome")]
        for cle in cles:
            a = agg[(pari, strat) + cle]
            a[per][0].append(m)
            a[per][1].append(g)

    testees, candidates, res = 0, [], []
    for cle, a in agg.items():
        nA, nB = len(a["A"][0]), len(a["B"][0])
        rA, rB = roi(*a["A"]), roi(*a["B"])
        ligne = {"pari": cle[0], "strategie": cle[1], "critere": cle[2], "valeur": cle[3] if len(cle) > 3 else "",
                 "nA": nA, "roiA": rA, "nB": nB, "roiB": rB}
        res.append(ligne)
        if nA >= MIN_A:
            testees += 1
            if rA is not None and rA > 0:
                candidates.append(ligne)
    for l in candidates:
        a = agg[(l["pari"], l["strategie"], l["critere"]) + ((l["valeur"],) if l["valeur"] != "" else ())]
        l["icA"] = ic_bas(*a["A"])
        if l["nB"] >= MIN_B:
            l["icB"] = ic_bas(*a["B"])
            l["icAB"] = ic_bas(a["A"][0] + a["B"][0], a["A"][1] + a["B"][1])
    tiennent = [l for l in candidates if l["nB"] >= MIN_B and l["roiB"] > 0]
    solides = [l for l in tiennent if l["icAB"][0] > 0]
    json.dump({"coupure": coupure, "testees": testees, "candidates": candidates, "tout": res}, open(sortie, "w", encoding="utf-8"),
              ensure_ascii=False, default=float)

    print(f"\nCases testées (≥ {MIN_A} courses en recherche) : {testees}")
    print(f"Positives en recherche : {len(candidates)} ({100*len(candidates)/max(1,testees):.1f} %)")
    print(f"... qui restent positives en contrôle (≥ {MIN_B} courses) : {len(tiennent)} "
          f"sur {sum(1 for l in candidates if l['nB'] >= MIN_B)} contrôlables")
    print(f"... dont gain sûr sur l'ensemble (bas de l'IC 95 % > 0) : {len(solides)}")
    f = lambda x: "–" if x is None else f"{100*x:+.1f} %"
    print("\nCandidates qui tiennent en contrôle :")
    for l in sorted(tiennent, key=lambda l: -l["roiB"]):
        print(f"  {l['pari']:<38} {l['strategie']:<8} {l['critere']}={l['valeur']:<28} "
              f"A: {l['nA']:>4} {f(l['roiA'])}  B: {l['nB']:>4} {f(l['roiB'])}  IC A+B [{f(l['icAB'][0])} ; {f(l['icAB'][1])}]")
    print("\nRéférence (toutes courses) :")
    for l in sorted((l for l in res if l["critere"] == "tout"), key=lambda l: (l["pari"], l["strategie"])):
        print(f"  {l['pari']:<38} {l['strategie']:<8} A: {l['nA']:>4} {f(l['roiA'])}  B: {l['nB']:>4} {f(l['roiB'])}")


if __name__ == "__main__":
    main(sys.argv[1])
