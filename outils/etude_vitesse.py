"""Indice de vitesse corrigé (trot) : la réduction kilométrique d'une course passée dépend de la distance, du type de
départ, de l'hippodrome et de la spécialité. On la compare donc au temps « habituel » dans ces conditions (appris
uniquement sur les courses passées), et à celui du vainqueur de la course. Question : cet indice débusque-t-il mieux
les outsiders qui finissent dans les 3 premiers que la réduction brute ?
Sans fuite : pour une course du jour J, seules les courses < J comptent. Recherche avant le 1er août 2026,
contrôle après. Courses de trot d'au moins 8 partants. Lecture seule."""
from collections import defaultdict, deque
from datetime import date

import numpy as np

from pmutracker import db
from pmutracker.features import load_history

COUPURE = "2026-08-01"
RNG = np.random.default_rng(11)


def red(x):
    try:
        v = int(x)
        return v if 60000 <= v <= 100000 else None
    except (TypeError, ValueError):
        return None


def cles(c):
    sp = c.get("specialite") or "?"
    dep = "AUTO" if c.get("depart_type") == "AUTOSTART" else "VOLTE"
    d = int((c.get("distance") or 0) // 250)
    return (sp, dep, c.get("hippodrome_code"), d), (sp, dep, d), (sp, dep)


def bande(k):
    return "10-20" if k < 20 else "20-40" if k < 40 else "40+"


def main():
    base = defaultdict(lambda: [0.0, 0])          # somme, nombre des réductions par conditions
    chevaux = defaultdict(lambda: deque(maxlen=8))
    pending, jour_cour = [], None
    obs, courses = [], []

    def habituel(c):
        for k in cles(c):
            s, n = base[k]
            if n >= 40:
                return s / n
        return None

    with db.session() as con:
        for c, ps in load_history(con):
            if c.get("groupe") != "TROT":
                continue
            j = date.fromisoformat(c["jour"])
            if c["jour"] != jour_cour:                    # résultats des jours précédents intégrés ici
                for jj, cc, runs in pending:
                    h = habituel(cc)                      # « habituel » d'avant cette course
                    temps = [r for _, r in runs if r]
                    meilleur = min(temps) if temps else None
                    for cid, r in runs:
                        if cid:
                            chevaux[cid].append({"jour": jj, "brut": r, "corr": (r - h) if (r and h) else None,
                                                 "ecart": (r - meilleur) if (r and meilleur) else None,
                                                 "alloc": cc.get("allocation") or 0})
                    for _, r in runs:
                        if r:
                            for k in cles(cc):
                                base[k][0] += r
                                base[k][1] += 1
                pending, jour_cour = [], c["jour"]
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            if c["arrivee_definitive"]:
                pending.append((j, c, [(p.get("cheval_id"), red(p.get("red_km"))) for p in actifs]))
            if not (c["arrivee_definitive"] and len(actifs) >= 8
                    and all(p.get("cote_finale") and p["cote_finale"] > 1 for p in actifs)):
                continue
            per = "A" if c["jour"] < COUPURE else "B"
            ind = {}
            for p in actifs:
                runs = [r for r in chevaux.get(p.get("cheval_id"), ()) if (j - r["jour"]).days <= 365][-5:]
                b = [r["brut"] for r in runs if r["brut"]]
                co = sorted(r["corr"] for r in runs if r["corr"] is not None)
                ec = [r["ecart"] for r in runs if r["ecart"] is not None]
                ind[p["num"]] = {
                    "Réduction brute (meilleure des 5 dernières)": min(b) if b else None,
                    "Corrigée : meilleure des 5 dernières": co[0] if co else None,
                    "Corrigée : moyenne des 2 meilleures": float(np.mean(co[:2])) if len(co) >= 2 else None,
                    "Écart au vainqueur (moyenne des 5 dernières)": float(np.mean(ec)) if ec else None,
                    "Corrigée récente (dernière course)": runs[-1]["corr"] if runs and runs[-1]["corr"] is not None else None,
                }
            noms = list(next(iter(ind.values())).keys())
            rangs = {}
            for n in noms:
                vals = sorted((v[n], num) for num, v in ind.items() if v[n] is not None)
                rangs[n] = {num: i + 1 for i, (_, num) in enumerate(vals)}
            # indice mixte : moyenne des rangs « corrigée 2 meilleures » et « écart au vainqueur »
            m = {}
            for num in ind:
                r1, r2 = rangs[noms[2]].get(num), rangs[noms[3]].get(num)
                if r1 and r2:
                    m[num] = (r1 + r2) / 2
            rangs["Mixte : corrigée + écart au vainqueur"] = {num: i + 1 for i, num in enumerate(sorted(m, key=m.get))}
            out = []
            for p in actifs:
                k = p["cote_finale"]
                o = {"per": per, "cote": k, "bande": bande(k), "place": p.get("position") is not None and p["position"] <= 3,
                     "rang": {n: r.get(p["num"]) for n, r in rangs.items()}, "dispo": sum(1 for v in rangs[noms[0]].values())}
                obs.append(o)
                if k >= 10:
                    out.append(o)
            courses.append({"per": per, "out": out, "tous": [o for o in obs[-len(actifs):]]})

    pc = lambda x: f"{100 * x:.0f} %"
    noms = list(obs[0]["rang"].keys())
    print(f"{len(courses)} courses de trot (≥ 8 partants) · {len(obs)} chevaux · recherche avant le {COUPURE}")
    for n in noms:
        print(f"   {n:<48} disponible pour {pc(np.mean([o['rang'][n] is not None for o in obs]))} des chevaux")

    ref = {(per, b): np.mean([o["place"] for o in obs if o["per"] == per and o["cote"] >= 10 and o["bande"] == b])
           for per in "AB" for b in ("10-20", "20-40", "40+")}

    print("\n1. Tous les chevaux : n°1 de l'indice dans la course → % dans les 3 premiers (le favori : pour comparer)")
    for per in "AB":
        cs = [c for c in courses if c["per"] == per]
        fav = np.mean([min(c["tous"], key=lambda o: o["cote"])["place"] for c in cs])
        print(f"   [{per}] favori des parieurs : {pc(fav)}")
        for n in noms:
            v = [o["place"] for c in cs for o in c["tous"] if o["rang"][n] == 1]
            print(f"       n°1 « {n} » : {pc(np.mean(v))}")

    print("\n2. Outsiders (≥ 10) dans le top 3 de l'indice : à cote égale, combien de fois plus souvent placés")
    for n in noms:
        txt = []
        for per in "AB":
            s = [o for o in obs if o["per"] == per and o["cote"] >= 10 and o["rang"][n] is not None and o["rang"][n] <= 3]
            reel = sum(o["place"] for o in s); att = sum(ref[per, o["bande"]] for o in s)
            txt.append(f"{per} {len(s):>5} · placés {pc(reel / len(s)):>5} · ×{reel / att:.2f}")
        print(f"   {n:<48} " + "   |   ".join(txt))
        for b in ("10-20", "20-40", "40+"):
            txt = []
            for per in "AB":
                s = [o for o in obs if o["per"] == per and o["cote"] >= 10 and o["bande"] == b and o["rang"][n] is not None and o["rang"][n] <= 3]
                txt.append(f"{per} {len(s):>4} · {pc(np.mean([o['place'] for o in s])):>5} (autres {pc(ref[per, b])})")
            print(f"        cote {b:<6} " + "   |   ".join(txt))

    print("\n3. Désigner un outsider par course (≥ 2 outsiders) → % dans les 3 premiers")
    for per in "AB":
        cs = [c for c in courses if c["per"] == per and len(c["out"]) >= 2]
        court = np.mean([min(c["out"], key=lambda o: o["cote"])["place"] for c in cs])
        hasard = np.mean([c["out"][RNG.integers(len(c["out"]))]["place"] for c in cs])
        print(f"   [{per}] {len(cs)} courses · plus petite cote des outsiders {pc(court)} · au hasard {pc(hasard)}")
        for n in noms:
            v, v1020 = [], []
            for c in cs:
                avec = [o for o in c["out"] if o["rang"][n] is not None]
                if avec:
                    v.append(min(avec, key=lambda o: o["rang"][n])["place"])
                    b = [o for o in avec if o["cote"] < 20]
                    if b:
                        v1020.append(min(b, key=lambda o: o["rang"][n])["place"])
            print(f"       le plus rapide selon « {n} » : {pc(np.mean(v))} ({len(v)} courses) · parmi les 10-20 : {pc(np.mean(v1020))} ({len(v1020)})")
        # même nombre de courses : plus petite cote parmi les 10-20
        v = [min([o for o in c["out"] if o["cote"] < 20], key=lambda o: o["cote"])["place"] for c in cs if any(o["cote"] < 20 for o in c["out"])]
        print(f"       pour comparer, plus petite cote parmi les 10-20 : {pc(np.mean(v))} ({len(v)})")

    # 4. cote + indice : note apprise sur A, désignation testée sur B
    n = "Mixte : corrigée + écart au vainqueur"
    def X(o, nb):
        r = o["rang"][n]
        return [1.0, np.log(o["cote"]), (r / nb) if r else 0.5, float(r is None), float(r is not None and r <= 3)]
    A = [(o, len(c["tous"])) for c in courses if c["per"] == "A" for o in c["out"]]
    XA = np.array([X(o, nb) for o, nb in A]); yA = np.array([o["place"] for o, _ in A], float)
    w = np.zeros(XA.shape[1])
    for _ in range(25):
        p = 1 / (1 + np.exp(-XA @ w))
        H = XA.T @ (XA * (p * (1 - p))[:, None]) + 1e-2 * np.eye(len(w))
        w -= np.linalg.solve(H, XA.T @ (p - yA) + 1e-2 * w)
    print("\n4. Note « cote + vitesse » (apprise sur A) : outsider désigné")
    for per in "AB":
        cs = [c for c in courses if c["per"] == per and len(c["out"]) >= 2]
        v = [max(c["out"], key=lambda o: np.array(X(o, len(c["tous"]))) @ w)["place"] for c in cs]
        v2 = []
        for c in cs:
            sc = sorted(c["out"], key=lambda o: -(np.array(X(o, len(c["tous"]))) @ w))
            v2.append(sc[0]["place"] or sc[1]["place"])
        print(f"   [{per}] 1 désigné : {pc(np.mean(v))} · 2 désignés, au moins un placé : {pc(np.mean(v2))}")


if __name__ == "__main__":
    main()
