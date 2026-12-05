"""Comment débusquer les grosses cotes (10 contre 1 et plus) qui finissent dans les 3 premiers ?
Question de détection, pas de rentabilité : à cote égale, quels indices connus AVANT le départ font qu'un outsider se
place plus souvent que les autres outsiders ? Puis : si l'on désigne dans chaque course « l'outsider à surveiller »,
se place-t-il plus souvent qu'un outsider pris au hasard ?
Sans fuite : pour une course du jour J, seules les courses < J comptent. Recherche avant le 1er août 2026,
contrôle après (jamais regardé). Courses d'au moins 8 partants. Lecture seule."""
from collections import defaultdict, deque
from datetime import date

import numpy as np

from pmutracker import db
from pmutracker.features import load_history
from pmutracker.parsing import parse_musique

COUPURE = "2026-08-01"
DEFERRE = {"D4", "DA", "DP", "PA-DP", "DA-PP"}
LOURD = {"Lourd", "Très lourd", "Collant", "Très souple"}


def bande(k):
    return "10-20" if k < 20 else "20-40" if k < 40 else "40+"


def taux(dq, jour, jours):
    while dq and (jour - dq[0][0]).days > jours:
        dq.popleft()
    n = len(dq)
    return (sum(g for _, g in dq) / n if n else 0.0), n


def main():
    chevaux = defaultdict(lambda: deque(maxlen=10))
    jock, entr = defaultdict(deque), defaultdict(deque)
    pending, jour_cour = [], None
    obs, courses = [], []
    with db.session() as con:
        for c, ps in load_history(con):
            j = date.fromisoformat(c["jour"])
            if c["jour"] != jour_cour:
                for jj, p, cc in pending:
                    if p.get("cheval_id"):
                        chevaux[p["cheval_id"]].append({
                            "jour": jj, "pos": p.get("position"), "jockey": p.get("jockey_key"), "ferrure": p.get("ferrure"),
                            "oeil": p.get("oeilleres"), "hippo": cc.get("hippodrome_code"), "dist": cc.get("distance") or 0,
                            "alloc": cc.get("allocation") or 0, "red": int(p["red_km"]) if (p.get("red_km") or "").isdigit() else None, "cote": p.get("cote_finale"),
                            "terrain": cc.get("terrain"), "nb": cc.get("nb_partants")})
                    g = int(p.get("position") == 1)
                    if p.get("jockey_key"):
                        jock[p["jockey_key"]].append((jj, g))
                    if p.get("entraineur_key"):
                        entr[p["entraineur_key"]].append((jj, g))
                pending, jour_cour = [], c["jour"]
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            ok = (c["arrivee_definitive"] and len(actifs) >= 8
                  and all(p.get("cote_finale") and p["cote_finale"] > 1 for p in actifs))
            if ok:
                per = "A" if c["jour"] < COUPURE else "B"
                tri = sorted(actifs, key=lambda p: (p["cote_finale"], p["num"]))
                rang_m = {p["num"]: i + 1 for i, p in enumerate(tri)}
                # repères « dans la course » : gains de l'année, meilleure réduction km récente (trot)
                gains = sorted(actifs, key=lambda p: -(p.get("gains_annee") or 0))
                rang_gains = {p["num"]: i + 1 for i, p in enumerate(gains)}
                best_red = {}
                for p in actifs:
                    rs = [r["red"] for r in chevaux.get(p.get("cheval_id"), ()) if r["red"]]
                    if rs:
                        best_red[p["num"]] = min(rs[-5:])
                ordre_red = sorted(best_red, key=best_red.get)
                rang_red = {n: i + 1 for i, n in enumerate(ordre_red)}
                lourd = c.get("terrain") in LOURD
                fav = tri[0]
                fm = parse_musique(fav.get("musique"))[:5]
                course_out = []
                for p in actifs:
                    k = p["cote_finale"]
                    if k < 10:
                        continue
                    runs = list(chevaux.get(p.get("cheval_id"), ()))
                    last = runs[-1] if runs else None
                    mus = parse_musique(p.get("musique"))[:5]
                    pod5 = sum(x.podium for x in mus)
                    fautes = sum(x.incident for x in mus)
                    jw, jn = taux(jock[p["jockey_key"]], j, 90) if p.get("jockey_key") else (0, 0)
                    ew, en = taux(entr[p["entraineur_key"]], j, 30) if p.get("entraineur_key") else (0, 0)
                    allocs = [r["alloc"] for r in runs[-3:] if r["alloc"]]
                    top3 = lambda r: r["pos"] is not None and r["pos"] <= 3
                    nbc = p.get("nb_courses") or 0
                    ref = p.get("cote_reference")
                    sig = {
                        "Au moins 2 podiums sur ses 5 dernières": pod5 >= 2,
                        "Aucun podium sur ses 5 dernières": bool(mus) and pod5 == 0,
                        "Podium à sa dernière course": bool(mus) and mus[0].podium,
                        "Gagnant sur ses 5 dernières": any(x.gagne for x in mus),
                        "Aucune faute sur ses 5 dernières": bool(mus) and fautes == 0,
                        "2 fautes ou plus sur ses 5 dernières": fautes >= 2,
                        "Placé dans 30 % ou plus de sa carrière": nbc >= 5 and (p.get("nb_places") or 0) / nbc >= 0.30,
                        "Dans le top 3 des gains de l'année de la course": rang_gains[p["num"]] <= 3,
                        "Top 3 des meilleures réductions km récentes (trot)": c.get("groupe") == "TROT" and rang_red.get(p["num"], 99) <= 3,
                        "Déjà placé à une cote de 10 ou plus": any(top3(r) and (r["cote"] or 0) >= 10 for r in runs),
                        "Déjà placé sur cet hippodrome": any(top3(r) and r["hippo"] == c.get("hippodrome_code") for r in runs),
                        "Déjà placé sur cette distance (± 100 m)": any(top3(r) and abs(r["dist"] - (c.get("distance") or 0)) <= 100 for r in runs),
                        "Terrain lourd, déjà placé sur lourd": lourd and any(top3(r) and r["terrain"] in LOURD for r in runs),
                        "Descend de catégorie (allocation ≤ 60 %)": len(allocs) >= 2 and (c.get("allocation") or 0) <= 0.6 * np.mean(allocs),
                        "Monte de catégorie (≥ 150 %)": len(allocs) >= 2 and (c.get("allocation") or 0) >= 1.5 * np.mean(allocs),
                        "Cote en forte baisse depuis le matin (≥ 30 %)": bool(ref) and k <= 0.7 * ref,
                        "Cote en hausse depuis le matin (≥ 30 %)": bool(ref) and k >= 1.3 * ref,
                        "Changement de driver/jockey": bool(last) and last["jockey"] != p.get("jockey_key"),
                        "Driver/jockey en réussite (≥ 15 % sur 90 j)": jn >= 30 and jw >= 0.15,
                        "Entraîneur en forme (≥ 20 % sur 30 j)": en >= 10 and ew >= 0.20,
                        "Déferré, ne l'était pas la dernière fois": bool(last) and p.get("ferrure") in DEFERRE and last["ferrure"] not in DEFERRE,
                        "Œillères pour la 1re fois": bool(last) and (p.get("oeilleres") or "SANS_OEILLERES") != "SANS_OEILLERES" and (last["oeil"] or "SANS_OEILLERES") == "SANS_OEILLERES",
                        "Rentrée après 60 jours ou plus": bool(last) and (j - last["jour"]).days >= 60,
                        "A couru il y a moins de 15 jours": bool(last) and (j - last["jour"]).days < 15,
                        "Bonne corde (1 à 3)": p.get("place_corde") is not None and p["place_corde"] <= 3,
                        "Avis PMU positif": p.get("avis") == "POSITIF",
                        "Jeune (3-4 ans)": (p.get("age") or 9) <= 4,
                    }
                    o = {"per": per, "groupe": c.get("groupe"), "cid": c["course_id"], "cote": k, "bande": bande(k),
                         "rm": rang_m[p["num"]], "place": p.get("position") is not None and p["position"] <= 3, "sig": sig}
                    obs.append(o)
                    course_out.append(o)
                courses.append({"per": per, "groupe": c.get("groupe"), "n": len(actifs), "fav": fav["cote_finale"],
                                "fav_fautes": sum(x.incident for x in fm), "auto": c.get("depart_type") == "AUTOSTART",
                                "handicap": "HANDICAP" in (c.get("categorie") or "") or "handicap" in (c.get("libelle") or "").lower(),
                                "lourd": lourd, "quinte": bool(c.get("quinte")),
                                "surprise": any(o["place"] for o in course_out), "nb_out": len(course_out),
                                "out": course_out})
            for p in actifs:
                if c["arrivee_definitive"]:
                    pending.append((j, p, c))

    pc = lambda x: f"{100 * x:.0f} %"
    print(f"{len(courses)} courses (≥ 8 partants) · {len(obs)} outsiders (cote ≥ 10) · recherche avant le {COUPURE}")

    # référence : taux de place des outsiders par (discipline, tranche de cote), sur chaque période
    ref = {}
    for per in "AB":
        for g in ("TROT", "PLAT", "OBSTACLE"):
            for b in ("10-20", "20-40", "40+"):
                s = [o["place"] for o in obs if o["per"] == per and o["groupe"] == g and o["bande"] == b]
                ref[per, g, b] = np.mean(s) if s else 0
    print("\nRéférence : % d'outsiders placés (top 3), par tranche de cote")
    for g in ("TROT", "PLAT", "OBSTACLE"):
        print(f"   {g:<9} " + " · ".join(f"{b} : A {pc(ref['A', g, b])} B {pc(ref['B', g, b])}" for b in ("10-20", "20-40", "40+")))

    print("\n1. Indices : à cote égale, combien de fois PLUS (ou moins) souvent l'outsider se place  (1,00 = comme les autres)")
    lignes = []
    for nom in obs[0]["sig"]:
        res = {}
        for per in "AB":
            s = [o for o in obs if o["per"] == per and o["sig"][nom]]
            if len(s) < 150:
                continue
            reel = sum(o["place"] for o in s)
            att = sum(ref[per, o["groupe"], o["bande"]] for o in s)
            res[per] = (len(s), reel / len(s), reel / att)
        if len(res) == 2:
            lignes.append((nom, res))
    for nom, r in sorted(lignes, key=lambda t: -(t[1]["A"][2] + t[1]["B"][2])):
        a, b = r["A"], r["B"]
        print(f"   {nom:<52} A {a[0]:>6} · placés {pc(a[1]):>5} · ×{a[2]:.2f}   |   B {b[0]:>6} · {pc(b[1]):>5} · ×{b[2]:.2f}")

    print("\n2. Dans quelles courses un outsider (≥ 10) finit-il dans les 3 premiers ?")
    filtres = {
        "toutes": lambda c: True,
        "trot attelé autostart": lambda c: c["groupe"] == "TROT" and c["auto"],
        "trot départ volté": lambda c: c["groupe"] == "TROT" and not c["auto"],
        "favori à 4 ou plus (pas de grand favori)": lambda c: c["fav"] >= 4,
        "grand favori (moins de 2)": lambda c: c["fav"] < 2,
        "favori avec 2 fautes ou plus sur 5": lambda c: c["fav_fautes"] >= 2,
        "14 partants ou plus": lambda c: c["n"] >= 14,
        "8 à 10 partants": lambda c: c["n"] <= 10,
        "handicap": lambda c: c["handicap"],
        "terrain lourd": lambda c: c["lourd"],
        "Quinté+": lambda c: c["quinte"],
    }
    for g in (None, "TROT", "PLAT", "OBSTACLE"):
        print(f"   — {g or 'toutes disciplines'}")
        for nom, f in filtres.items():
            v = {per: [c["surprise"] for c in courses if c["per"] == per and (g is None or c["groupe"] == g) and f(c)] for per in "AB"}
            if len(v["A"]) >= 100 and len(v["B"]) >= 50:
                print(f"      {nom:<42} A {len(v['A']):>5} courses · {pc(np.mean(v['A'])):>5}   |   B {len(v['B']):>5} · {pc(np.mean(v['B'])):>5}")

    # 3. désignation : un score appris sur A (régression logistique), appliqué à B
    noms = [n for n, _ in lignes]
    def X(o):
        return [1.0, np.log(o["cote"]), float(o["groupe"] == "TROT"), float(o["groupe"] == "OBSTACLE")] + [float(o["sig"][n]) for n in noms]
    A = [o for o in obs if o["per"] == "A"]
    XA, yA = np.array([X(o) for o in A]), np.array([o["place"] for o in A], float)
    w = np.zeros(XA.shape[1])
    for _ in range(25):                                   # Newton, petite régularisation
        pr = 1 / (1 + np.exp(-XA @ w))
        H = XA.T @ (XA * (pr * (1 - pr))[:, None]) + 1e-2 * np.eye(len(w))
        w -= np.linalg.solve(H, XA.T @ (pr - yA) + 1e-2 * w)
    print("\n3. Désigner « l'outsider à surveiller » dans chaque course (score appris sur A, testé sur B jamais vu)")
    rng = np.random.default_rng(1)
    for per in "AB":
        for g in (None, "TROT", "PLAT", "OBSTACLE"):
            cs = [c for c in courses if c["per"] == per and c["nb_out"] >= 2 and (g is None or c["groupe"] == g)]
            if not cs:
                continue
            choix, court, hasard, deux, deux_court = [], [], [], [], []
            for c in cs:
                sc = sorted(c["out"], key=lambda o: -float(np.array(X(o)) @ w))
                choix.append(sc[0]["place"])
                deux.append(sc[0]["place"] or sc[1]["place"])
                parcote = sorted(c["out"], key=lambda o: o["cote"])
                court.append(parcote[0]["place"])
                deux_court.append(parcote[0]["place"] or parcote[1]["place"])
                hasard.append(c["out"][rng.integers(len(c["out"]))]["place"])
            print(f"   [{per}] {g or 'toutes':<9} {len(cs):>5} courses · placé : désigné {pc(np.mean(choix)):>5} · "
                  f"plus petite cote des outsiders {pc(np.mean(court)):>5} · au hasard {pc(np.mean(hasard)):>5}"
                  f"   || 2 désignés, au moins 1 placé {pc(np.mean(deux)):>5} (2 plus petites cotes {pc(np.mean(deux_court))})")
    print("\n4. Trot : indices cumulés (à cote égale, ×1,00 = comme les autres outsiders)")
    R = "Top 3 des meilleures réductions km récentes (trot)"; D = "Déferré, ne l'était pas la dernière fois"
    E = "Entraîneur en forme (≥ 20 % sur 30 j)"; B_ = "Cote en forte baisse depuis le matin (≥ 30 %)"
    combos = {"réduction km top 3": [R], "réduction km top 3 + déferré": [R, D], "réduction km top 3 + cote en baisse": [R, B_],
              "déferré + cote en baisse": [D, B_], "réduction km top 3 + déferré + cote en baisse": [R, D, B_],
              "réduction km top 3 + entraîneur en forme": [R, E]}
    for nom, cles in combos.items():
        txt = []
        for per in "AB":
            s = [o for o in obs if o["per"] == per and o["groupe"] == "TROT" and all(o["sig"][k] for k in cles)]
            if s:
                reel = sum(o["place"] for o in s); att = sum(ref[per, o["groupe"], o["bande"]] for o in s)
                txt.append(f"{per} {len(s):>5} · placés {pc(reel / len(s)):>5} · ×{reel / att:.2f}")
        print(f"   {nom:<48} " + "   |   ".join(txt))
    for b in ("10-20", "20-40", "40+"):
        txt = []
        for per in "AB":
            s = [o for o in obs if o["per"] == per and o["groupe"] == "TROT" and o["bande"] == b and o["sig"][R] and o["sig"][D]]
            if s:
                txt.append(f"{per} {len(s):>4} · placés {pc(np.mean([o['place'] for o in s])):>5} (autres : {pc(ref[per, 'TROT', b])})")
        print(f"   réduction km + déferré, cote {b:<6} " + "   |   ".join(txt))
    print("\n   Poids appris (au-delà de la cote) :")
    for n, v in sorted(zip(noms, w[4:]), key=lambda t: -abs(t[1]))[:12]:
        print(f"      {v:+.2f}  {n}")


if __name__ == "__main__":
    main()
