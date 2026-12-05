"""Sexe, âge, œillères et poids porté : à cote égale, font-ils gagner ou placer plus (ou moins) souvent ?
- Sexe : femelle (F), hongre (H), mâle (M) ; femelle face aux mâles ou entre femelles.
- Âge : par discipline, et relatif au lot (plus jeune, plus vieux).
- Œillères : classiques, australiennes ; pose et retrait par rapport à la dernière course.
- Poids porté (plat, obstacle) : écart à la moyenne du lot, plus lourd / plus léger, changement depuis la dernière course.
(La décharge d'apprenti et le poids du cheval ne sont pas fournis par le PMU dans nos données.)
Deux mesures : % réel de victoires et de places (utile à la note historique, sans cote) et × = réel / attendu d'après
la cote (utile au calcul des chances : la foule en tient-elle compte ?). Sans fuite : pour une course du jour J, seules
les courses < J comptent. Recherche avant le 1er août 2026, contrôle après. Courses d'au moins 8 partants avec cotes.
Lecture seule. Usage : PYTHONPATH=. python outils/etude_sexe_age_oeilleres_poids.py"""
from collections import defaultdict
from datetime import date

import numpy as np

from pmutracker import db
from pmutracker.features import load_history

COUPURE = "2026-08-01"
BANDES = (3, 6, 10, 20, 40)
RNG = np.random.default_rng(31)
SANS = "SANS_OEILLERES"


def bande(k):
    for i, b in enumerate(BANDES):
        if k < b:
            return i
    return len(BANDES)


def main():
    dernier = {}                       # cheval → (groupe, œillères, poids) de sa dernière course
    pending, jour_cour, obs = [], None, []
    with db.session() as con:
        for c, ps in load_history(con):
            if c["jour"] != jour_cour:
                for g, p in pending:
                    if p.get("cheval_id"):
                        dernier[p["cheval_id"]] = (g, p.get("oeilleres") or SANS, p.get("poids"))
                pending, jour_cour = [], c["jour"]
            g = c.get("groupe")
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            if c["arrivee_definitive"]:
                pending += [(g, p) for p in actifs]
            if g not in ("TROT", "PLAT", "OBSTACLE") or not (c["arrivee_definitive"] and len(actifs) >= 8 and all(
                    p.get("cote_finale") and p["cote_finale"] > 1 for p in actifs)):
                continue
            inv = {p["num"]: 1 / p["cote_finale"] for p in actifs}
            tot = sum(inv.values())
            sexes = {p.get("sexe") for p in actifs}
            ages = [p["age"] for p in actifs if p.get("age")]
            poids = [p["poids"] for p in actifs if p.get("poids")]
            pm = np.mean(poids) if len(poids) >= 6 else None
            for p in actifs:
                a, s, oe = p.get("age"), p.get("sexe"), p.get("oeilleres") or SANS
                d = dernier.get(p.get("cheval_id"))
                d_oe = d[1] if d and d[0] == g else None
                d_po = d[2] if d and d[0] == g else None
                autres = [x for x in ages]
                if a in autres:
                    autres.remove(a)
                sig = {
                    "Sexe : femelle": s == "F",
                    "Sexe : hongre": s == "H",
                    "Sexe : mâle (entier)": s == "M",
                    "Femelle face à des mâles ou hongres": s == "F" and bool(sexes & {"M", "H"}),
                    "Femelle dans une course entre femelles": s == "F" and sexes == {"F"},
                    "Le plus jeune du lot (seul)": bool(a) and bool(autres) and a < min(autres),
                    "Le plus vieux du lot (seul)": bool(a) and bool(autres) and a > max(autres),
                    "Œillères classiques": oe == "OEILLERES_CLASSIQUE",
                    "Œillères australiennes": oe == "OEILLERES_AUSTRALIENNES",
                    "Pose d'œillères (sans à la dernière)": d_oe is not None and d_oe == SANS and oe != SANS,
                    "Retrait des œillères (avec à la dernière)": d_oe is not None and d_oe != SANS and oe == SANS,
                    "Change de type d'œillères": d_oe is not None and SANS not in (d_oe, oe) and d_oe != oe,
                }
                if a:
                    if g == "TROT":
                        cl = "3 ans" if a <= 3 else "4 ans" if a == 4 else "5-6 ans" if a <= 6 else "7-8 ans" if a <= 8 else "9 ans et plus"
                    elif g == "PLAT":
                        cl = "2 ans" if a <= 2 else "3 ans" if a == 3 else "4-5 ans" if a <= 5 else "6-7 ans" if a <= 7 else "8 ans et plus"
                    else:
                        cl = "3-4 ans" if a <= 4 else "5-6 ans" if a <= 6 else "7-8 ans" if a <= 8 else "9 ans et plus"
                    sig[f"Âge : {cl}"] = True
                if g != "TROT" and pm is not None and p.get("poids"):
                    e = p["poids"] - pm
                    sig.update({
                        "Poids : 2 kg ou plus SOUS la moyenne du lot": e <= -2,
                        "Poids : 2 kg ou plus AU-DESSUS de la moyenne": e >= 2,
                        "Poids : le plus lourd du lot": p["poids"] == max(poids),
                        "Poids : le plus léger du lot": p["poids"] == min(poids),
                        "Allégé de 2 kg ou plus depuis sa dernière course": d_po is not None and p["poids"] <= d_po - 2,
                        "Alourdi de 2 kg ou plus depuis sa dernière course": d_po is not None and p["poids"] >= d_po + 2,
                    })
                k = p["cote_finale"]
                obs.append({"per": "A" if c["jour"] < COUPURE else "B", "groupe": g, "cote": k, "b": bande(k),
                            "pm": inv[p["num"]] / tot, "gagne": p.get("position") == 1,
                            "place": p.get("position") is not None and p["position"] <= 3,
                            "sig": [n for n, v in sig.items() if v]})
    ref = defaultdict(list)
    for o in obs:
        ref[o["per"], o["groupe"], o["b"]].append(o["place"])
    ref = {k: np.mean(v) for k, v in ref.items()}
    base = {(per, g): np.mean([o["place"] for o in obs if o["per"] == per and o["groupe"] == g]) for per in "AB" for g in ("TROT", "PLAT", "OBSTACLE")}
    print(f"{len(obs)} partants · recherche avant le {COUPURE} : {sum(o['per'] == 'A' for o in obs)}, contrôle : {sum(o['per'] == 'B' for o in obs)}")

    def ic(x, e):
        idx = RNG.integers(0, len(x), size=(1000, len(x)))
        return np.percentile(x[idx].sum(1) / e[idx].sum(1), [2.5, 97.5])

    for g in ("TROT", "PLAT", "OBSTACLE"):
        O = [o for o in obs if o["groupe"] == g]
        noms = sorted({n for o in O for n in o["sig"]})
        print(f"\n=== {g} — % placé moyen : {100 * base['A', g]:.0f} / {100 * base['B', g]:.0f} %   "
              "(× réel / attendu d'après la cote ; recherche / contrôle ; IC 95 % sur les deux)")
        print(f"   {'indice':<52} {'% placé':>12}   {'gagne':>13} {'IC':>12}    {'placé':>13} {'IC':>12}   effectifs")
        for n in noms:
            r = {}
            for per in "AB":
                s = [o for o in O if o["per"] == per and n in o["sig"]]
                if len(s) >= 150:
                    r[per] = (np.array([o["gagne"] for o in s], float), np.array([o["pm"] for o in s]),
                              np.array([o["place"] for o in s], float), np.array([ref[o["per"], g, o["b"]] for o in s]))
            if len(r) < 2:
                continue
            a, b = r["A"], r["B"]
            t = [np.concatenate([a[i], b[i]]) for i in range(4)]
            iw, ip = ic(t[0], t[1]), ic(t[2], t[3])
            xw = (a[0].sum() / a[1].sum(), b[0].sum() / b[1].sum())
            xp = (a[2].sum() / a[3].sum(), b[2].sum() / b[3].sum())
            st = lambda x, i: "★" if (i[0] > 1 or i[1] < 1) and (x[0] - 1) * (x[1] - 1) > 0 else " "
            print(f"   {n:<52} {100 * a[2].mean():4.0f} / {100 * b[2].mean():3.0f} %   ×{xw[0]:.2f} ×{xw[1]:.2f} [{iw[0]:.2f}-{iw[1]:.2f}]{st(xw, iw)}"
                  f"  ×{xp[0]:.2f} ×{xp[1]:.2f} [{ip[0]:.2f}-{ip[1]:.2f}]{st(xp, ip)}   {len(a[0])}/{len(b[0])}")
    print("\n★ = même sens sur les deux périodes et IC 95 % entièrement d'un côté de 1 : la foule se trompe à coup sûr")


if __name__ == "__main__":
    main()
