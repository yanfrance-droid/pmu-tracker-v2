"""Drivers, entraîneurs, propriétaires et écuries : à cote égale, ces indices font-ils gagner ou placer plus souvent ?
Pistes de turfistes : propriétaire en forme, chevaux « en écurie » (deux chevaux du même propriétaire couplés),
montée en gamme du driver, duo habituel driver-entraîneur, entraîneur qui drive lui-même, driver en réussite sur
l'hippodrome, driver déjà gagnant avec le cheval.
Mesure : × = victoires (ou places) réelles / attendues d'après la cote, pour tous les chevaux puis pour les outsiders
(cote ≥ 10). Sans fuite : pour une course du jour J, seules les courses < J comptent. Recherche avant le 1er août
2026, contrôle après (jamais regardé). Courses d'au moins 8 partants avec cotes. Lecture seule.
Usage : PYTHONPATH=. python outils/etude_drivers_ecuries.py"""
from collections import defaultdict, deque
from datetime import date

import numpy as np

from pmutracker import db
from pmutracker.features import load_history

COUPURE = "2026-08-01"
BANDES = (3, 6, 10, 20, 40)
RNG = np.random.default_rng(17)


def bande(k):
    for i, b in enumerate(BANDES):
        if k < b:
            return i
    return len(BANDES)


def taux(dq, jour, jours, cle=lambda x: x[1]):
    v = [cle(x) for x in dq if 0 < (jour - x[0]).days <= jours]
    return (sum(v) / len(v) if v else 0.0), len(v)


def main():
    jock = defaultdict(deque)          # (jour, gagne, hippo, entraineur)
    entr = defaultdict(deque)          # (jour, jockey)
    prop = defaultdict(deque)          # (jour, gagne)
    chev = defaultdict(lambda: deque(maxlen=10))   # (jockey, gagne)
    pending, jour_cour = [], None
    obs = []
    with db.session() as con:
        for c, ps in load_history(con):
            j = date.fromisoformat(c["jour"])
            if c["jour"] != jour_cour:
                for jj, p, cc in pending:
                    g = int(p.get("position") == 1)
                    if p.get("jockey_key"):
                        jock[p["jockey_key"]].append((jj, g, cc.get("hippodrome_code"), p.get("entraineur_key")))
                    if p.get("entraineur_key"):
                        entr[p["entraineur_key"]].append((jj, p.get("jockey_key")))
                    if p.get("proprietaire"):
                        prop[p["proprietaire"]].append((jj, g))
                    if p.get("cheval_id"):
                        chev[p["cheval_id"]].append((p.get("jockey_key"), g))
                for d in (jock, entr, prop):            # on garde un an
                    for k in list(d):
                        q = d[k]
                        while q and (j - q[0][0]).days > 365:
                            q.popleft()
                pending, jour_cour = [], c["jour"]
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            if c["arrivee_definitive"]:
                pending += [(j, p, c) for p in actifs]
            if not (c["arrivee_definitive"] and len(actifs) >= 8
                    and all(p.get("cote_finale") and p["cote_finale"] > 1 for p in actifs)):
                continue
            per = "A" if c["jour"] < COUPURE else "B"
            inv = {p["num"]: 1 / p["cote_finale"] for p in actifs}
            tot = sum(inv.values())
            couples = defaultdict(list)                 # écurie : lettre de couplage
            for p in actifs:
                if p.get("ecurie"):
                    couples[p["ecurie"]].append(p)
            for p in actifs:
                k = p["cote_finale"]
                jk, ek = p.get("jockey_key"), p.get("entraineur_key")
                jw, jn = taux(jock[jk], j, 90) if jk else (0, 0)
                hipp = [x for x in jock[jk] if x[2] == c.get("hippodrome_code")] if jk else []
                hw, hn = (sum(x[1] for x in hipp) / len(hipp), len(hipp)) if hipp else (0, 0)
                runs = list(chev.get(p.get("cheval_id"), ()))
                ancien = runs[-1][0] if runs else None
                aw, an = taux(jock[ancien], j, 90) if ancien else (0, 0)
                nouveau = bool(runs) and ancien != jk
                er = [x for x in entr[ek] if 0 < (j - x[0]).days <= 90] if ek else []
                part = (sum(x[1] == jk for x in er) / len(er)) if er else 0.0
                pw, pn = taux(prop[p["proprietaire"]], j, 90) if p.get("proprietaire") else (0, 0)
                ec = couples.get(p.get("ecurie"), []) if p.get("ecurie") else []
                sig = {
                    "Driver/jockey en réussite (≥ 15 % sur 90 j) — référence": jn >= 30 and jw >= 0.15,
                    "Propriétaire en forme (≥ 15 % sur 90 j, ≥ 10 courses)": pn >= 10 and pw >= 0.15,
                    "Propriétaire sans victoire (≥ 15 courses sur 90 j)": pn >= 15 and pw == 0,
                    "En écurie (couplé avec un cheval du même propriétaire)": len(ec) >= 2,
                    "En écurie, le plus joué du couple": len(ec) >= 2 and k == min(x["cote_finale"] for x in ec),
                    "En écurie, le moins joué du couple": len(ec) >= 2 and k > min(x["cote_finale"] for x in ec),
                    "Montée en gamme du driver (+5 points sur 90 j)": nouveau and jn >= 20 and an >= 10 and jw >= aw + 0.05,
                    "Descente en gamme du driver (−5 points)": nouveau and jn >= 20 and an >= 10 and jw <= aw - 0.05,
                    "Driver vedette nouveau sur le cheval (≥ 20 %, ≥ 50 courses)": nouveau and jn >= 50 and jw >= 0.20,
                    "Duo habituel driver-entraîneur (≥ 30 % de ses courses)": len(er) >= 10 and part >= 0.30,
                    "Driver de passage pour l'entraîneur (< 5 %)": len(er) >= 20 and part < 0.05,
                    "L'entraîneur drive ou monte lui-même": bool(jk) and jk == ek,
                    "Driver en réussite sur cet hippodrome (≥ 20 %, ≥ 10 courses)": hn >= 10 and hw >= 0.20,
                    "Driver déjà gagnant avec ce cheval": bool(jk) and any(x[0] == jk and x[1] for x in runs),
                    "Driver jamais associé à ce cheval": bool(runs) and bool(jk) and not any(x[0] == jk for x in runs),
                }
                obs.append({"per": per, "groupe": c.get("groupe"), "cote": k, "b": bande(k),
                            "pm": inv[p["num"]] / tot, "gagne": p.get("position") == 1,
                            "place": p.get("position") is not None and p["position"] <= 3,
                            "sig": [n for n, v in sig.items() if v]})
    noms = list(dict.fromkeys(n for o in obs for n in o["sig"]))
    ref = defaultdict(list)
    for o in obs:
        ref[o["per"], o["groupe"], o["b"]].append(o["place"])
    ref = {k: np.mean(v) for k, v in ref.items()}
    print(f"{len(obs)} chevaux · recherche avant le {COUPURE} : {sum(o['per'] == 'A' for o in obs)}, contrôle : {sum(o['per'] == 'B' for o in obs)}")
    print("× = réel / attendu d'après la cote, à cote égale (1,00 = comme les autres) ; IC 95 % sur les deux périodes réunies")

    def mesure(sel):
        w = np.array([o["gagne"] for o in sel], float); ew = np.array([o["pm"] for o in sel])
        pl = np.array([o["place"] for o in sel], float); ep = np.array([ref[o["per"], o["groupe"], o["b"]] for o in sel])
        return w, ew, pl, ep

    def ic(x, e):
        idx = RNG.integers(0, len(x), size=(1000, len(x)))
        r = x[idx].sum(1) / e[idx].sum(1)
        return np.percentile(r, [2.5, 97.5])

    for titre, filtre in (("TOUS LES CHEVAUX", lambda o: True), ("OUTSIDERS (cote ≥ 10)", lambda o: o["cote"] >= 10)):
        for grp in (None, "TROT", "PLAT"):
            print(f"\n=== {titre} — {grp or 'toutes disciplines'}")
            print(f"   {'indice':<62} {'gagne A':>8} {'B':>6} {'IC':>13}   {'placé A':>8} {'B':>6} {'IC':>13}   effectifs")
            for n in noms:
                res = {}
                for per in "AB":
                    sel = [o for o in obs if o["per"] == per and n in o["sig"] and filtre(o) and (grp is None or o["groupe"] == grp)]
                    if len(sel) >= 150:
                        res[per] = mesure(sel)
                if len(res) < 2:
                    continue
                a, b = res["A"], res["B"]
                tout = [np.concatenate([a[i], b[i]]) for i in range(4)]
                iw, ip = ic(tout[0], tout[1]), ic(tout[2], tout[3])
                sur = lambda r, i: "★" if (i[0] > 1 or i[1] < 1) and (r[0][0] - 1) * (r[1][0] - 1) > 0 else " "
                xw = (a[0].sum() / a[1].sum(), b[0].sum() / b[1].sum())
                xp = (a[2].sum() / a[3].sum(), b[2].sum() / b[3].sum())
                print(f"   {n:<62} ×{xw[0]:.2f} ×{xw[1]:.2f} [{iw[0]:.2f}-{iw[1]:.2f}]{sur([(xw[0],), (xw[1],)], iw)}"
                      f"  ×{xp[0]:.2f} ×{xp[1]:.2f} [{ip[0]:.2f}-{ip[1]:.2f}]{sur([(xp[0],), (xp[1],)], ip)}   {len(a[0])}/{len(b[0])}")
    print("\n★ = même sens sur les deux périodes et IC entièrement au-dessus (ou au-dessous) de 1 : effet sûr")


if __name__ == "__main__":
    main()
