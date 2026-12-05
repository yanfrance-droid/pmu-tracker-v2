"""Le déferrage au trot, en détail : premier déferrage (4 pieds ou partiel), nouveau déferrage, cheval regarni
(ferré à nouveau après avoir couru déferré), saison, et entraîneurs dont les déferrages « jour J » réussissent.
Mesure : × = victoires (ou places) réelles / attendues d'après la cote, à cote égale, pour tous les chevaux puis pour
les outsiders (cote ≥ 10). Sans fuite : pour une course du jour J, seules les courses < J comptent. Recherche avant
le 1er août 2026, contrôle après. Trot, courses d'au moins 8 partants avec cotes. Lecture seule. (Le terrain n'est
presque jamais renseigné au trot : pas d'analyse par terrain.)
Usage : PYTHONPATH=. python outils/etude_deferrage.py"""
from collections import defaultdict, deque
from datetime import date

import numpy as np

from pmutracker import db
from pmutracker.features import load_history

COUPURE = "2026-08-01"
DEFERRE = {"D4", "DA", "DP", "PA-DP", "DA-PP"}
BANDES = (3, 6, 10, 20, 40)
RNG = np.random.default_rng(29)


def bande(k):
    for i, b in enumerate(BANDES):
        if k < b:
            return i
    return len(BANDES)


def main():
    chev = defaultdict(list)                 # ferrures des courses passées (trot)
    entr_def = defaultdict(deque)            # entraîneur : (jour, placé) quand le cheval était nouvellement déferré
    entr_tous = defaultdict(deque)           # entraîneur : (jour, déferré ?) pour tous ses partants
    pending, jour_cour, obs = [], None, []
    with db.session() as con:
        for c, ps in load_history(con):
            j = date.fromisoformat(c["jour"])
            if c["jour"] != jour_cour:
                for jj, p, nouveau in pending:
                    ek = p.get("entraineur_key")
                    if ek:
                        entr_tous[ek].append((jj, p.get("ferrure") in DEFERRE))
                        if nouveau:
                            entr_def[ek].append((jj, p.get("position") is not None and p["position"] <= 3))
                    if p.get("cheval_id"):
                        chev[p["cheval_id"]].append(p.get("ferrure"))
                for d in (entr_def, entr_tous):
                    for k in list(d):
                        q = d[k]
                        while q and (j - q[0][0]).days > 365:
                            q.popleft()
                pending, jour_cour = [], c["jour"]
            if c.get("groupe") != "TROT":
                continue
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            ok = (c["arrivee_definitive"] and len(actifs) >= 8
                  and all(p.get("cote_finale") and p["cote_finale"] > 1 for p in actifs))
            inv = {p["num"]: 1 / p["cote_finale"] for p in actifs} if ok else {}
            tot = sum(inv.values()) if ok else 1
            for p in actifs:
                passe = chev.get(p.get("cheval_id"), []) if p.get("cheval_id") else []
                fer = p.get("ferrure")
                d_now = fer in DEFERRE
                last = passe[-1] if passe else "?"
                d_last = last in DEFERRE
                nouveau = bool(passe) and d_now and not d_last
                if c["arrivee_definitive"]:
                    pending.append((j, p, nouveau))
                if not ok:
                    continue
                ek = p.get("entraineur_key")
                ed = list(entr_def.get(ek, ())) if ek else []
                et = list(entr_tous.get(ek, ())) if ek else []
                part_def = (sum(x[1] for x in et) / len(et)) if et else 0
                reussite_def = (sum(x[1] for x in ed) / len(ed)) if ed else 0
                mois = j.month
                connu = len(passe) >= 3
                sig = {
                    "Déferré (tous cas confondus) — référence": d_now,
                    "D4 pour la 1re fois (≥ 3 courses connues)": connu and fer == "D4" and "D4" not in passe,
                    "D4 déjà vu, pas à la dernière (nouveau D4)": fer == "D4" and "D4" in passe and last != "D4",
                    "D4 comme à la dernière (habituel)": fer == "D4" and last == "D4",
                    "1er déferrage partiel (jamais déferré avant)": connu and fer in DEFERRE - {"D4"} and not any(x in DEFERRE for x in passe),
                    "Nouveau partiel (ferré à la dernière)": fer in DEFERRE - {"D4"} and bool(passe) and not d_last,
                    "Passe de partiel à D4": fer == "D4" and last in DEFERRE - {"D4"},
                    "Regarni (ferré, déferré à la dernière)": bool(passe) and not d_now and d_last,
                    "Regarni après un D4": bool(passe) and not d_now and last == "D4",
                    "Nouveau déferrage en hiver (nov.-févr.)": nouveau and mois in (11, 12, 1, 2),
                    "Nouveau déferrage au printemps-été (avr.-sept.)": nouveau and 4 <= mois <= 9,
                    "Nouveau déferrage, entraîneur qui réussit ses déferrages (placés ≥ 40 %, ≥ 8 cas)": nouveau and len(ed) >= 8 and reussite_def >= 0.40,
                    "Nouveau déferrage, entraîneur qui les rate (placés < 20 %, ≥ 8 cas)": nouveau and len(ed) >= 8 and reussite_def < 0.20,
                    "Nouveau déferrage, entraîneur qui déferre peu (< 30 % de ses partants)": nouveau and len(et) >= 20 and part_def < 0.30,
                    "Nouveau déferrage, entraîneur qui déferre beaucoup (≥ 70 %)": nouveau and len(et) >= 20 and part_def >= 0.70,
                }
                k = p["cote_finale"]
                obs.append({"per": "A" if c["jour"] < COUPURE else "B", "cote": k, "b": bande(k), "pm": inv[p["num"]] / tot,
                            "gagne": p.get("position") == 1, "place": p.get("position") is not None and p["position"] <= 3,
                            "sig": [n for n, v in sig.items() if v]})
    noms = list(dict.fromkeys(n for o in obs for n in o["sig"]))
    ref = defaultdict(list)
    for o in obs:
        ref[o["per"], o["b"]].append(o["place"])
    ref = {k: np.mean(v) for k, v in ref.items()}
    print(f"{len(obs)} partants de trot · recherche avant le {COUPURE} : {sum(o['per'] == 'A' for o in obs)}, contrôle : {sum(o['per'] == 'B' for o in obs)}")

    def ic(x, e):
        idx = RNG.integers(0, len(x), size=(1000, len(x)))
        return np.percentile(x[idx].sum(1) / e[idx].sum(1), [2.5, 97.5])

    for titre, filtre in (("TOUS LES CHEVAUX", lambda o: True), ("OUTSIDERS (cote ≥ 10)", lambda o: o["cote"] >= 10)):
        print(f"\n=== {titre}  (× réel / attendu d'après la cote ; recherche / contrôle ; IC 95 % sur les deux)")
        print(f"   {'indice':<84} {'gagne':>13} {'IC':>12}    {'placé':>13} {'IC':>12}   % placé     effectifs")
        for n in noms:
            r = {}
            for per in "AB":
                s = [o for o in obs if o["per"] == per and n in o["sig"] and filtre(o)]
                if len(s) >= 100:
                    r[per] = (np.array([o["gagne"] for o in s], float), np.array([o["pm"] for o in s]),
                              np.array([o["place"] for o in s], float), np.array([ref[o["per"], o["b"]] for o in s]))
            if len(r) < 2:
                continue
            a, b = r["A"], r["B"]
            t = [np.concatenate([a[i], b[i]]) for i in range(4)]
            iw, ip = ic(t[0], t[1]), ic(t[2], t[3])
            xw = (a[0].sum() / a[1].sum(), b[0].sum() / b[1].sum())
            xp = (a[2].sum() / a[3].sum(), b[2].sum() / b[3].sum())
            st = lambda x, i: "★" if (i[0] > 1 or i[1] < 1) and (x[0] - 1) * (x[1] - 1) > 0 else " "
            print(f"   {n:<84} ×{xw[0]:.2f} ×{xw[1]:.2f} [{iw[0]:.2f}-{iw[1]:.2f}]{st(xw, iw)}  ×{xp[0]:.2f} ×{xp[1]:.2f} [{ip[0]:.2f}-{ip[1]:.2f}]{st(xp, ip)}"
                  f"  {100 * a[2].mean():3.0f} / {100 * b[2].mean():3.0f} %   {len(a[0])}/{len(b[0])}")
    print("\n★ = même sens sur les deux périodes et IC 95 % entièrement d'un côté de 1 : effet sûr")


if __name__ == "__main__":
    main()
