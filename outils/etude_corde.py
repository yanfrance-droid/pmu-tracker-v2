"""La corde : handicap réel, et les parieurs en tiennent-ils compte ?
- Trot, départ autostart : numéro derrière l'autostart (1re ligne, 2e ligne, extérieur).
- Plat : corde rapportée au nombre de partants (intérieur / milieu / extérieur), selon la distance et la taille du
  champ ; puis par hippodrome : l'avantage de l'intérieur mesuré en recherche se retrouve-t-il au contrôle ?
Deux mesures : % réel de victoires et de places (le handicap « physique », utile à la note historique sans cote) et
× = réel / attendu d'après la cote (utile au calcul des chances : la foule en tient-elle déjà compte ?).
Recherche avant le 1er août 2026, contrôle après. Courses d'au moins 8 partants avec cotes. Lecture seule.
Usage : PYTHONPATH=. python outils/etude_corde.py"""
from collections import defaultdict

import numpy as np

from pmutracker import db

COUPURE = "2026-08-01"
RNG = np.random.default_rng(23)


def charger():
    with db.session() as con:
        cs = {r["course_id"]: dict(r) for r in con.execute(
            "SELECT course_id, jour, groupe, depart_type, distance, hippodrome_code, hippodrome FROM courses WHERE arrivee_definitive")}
        parts = defaultdict(list)
        for r in con.execute("SELECT course_id, num, cote_finale, place_corde, position, statut FROM partants"):
            if r["course_id"] in cs and r["statut"] != "NON_PARTANT":
                parts[r["course_id"]].append(dict(r))
    obs = []
    for cid, ps in parts.items():
        c = cs[cid]
        if len(ps) < 8 or any(not p["cote_finale"] or p["cote_finale"] <= 1 for p in ps):
            continue
        inv = {p["num"]: 1 / p["cote_finale"] for p in ps}
        tot = sum(inv.values())
        for p in ps:
            if p["place_corde"] is None:
                continue
            obs.append({"per": "A" if c["jour"] < COUPURE else "B", "groupe": c["groupe"], "auto": c["depart_type"] == "AUTOSTART",
                        "dist": c["distance"] or 0, "hippo": c["hippodrome"] or c["hippodrome_code"], "n": len(ps),
                        "corde": p["place_corde"], "rel": (p["place_corde"] - 1) / max(1, len(ps) - 1),
                        "pm": inv[p["num"]] / tot, "cote": p["cote_finale"],
                        "gagne": p["position"] == 1, "place": p["position"] is not None and p["position"] <= 3})
    return obs


def ligne(nom, sel_a, sel_b, n_partants_moy=True):
    def m(sel):
        w = np.array([o["gagne"] for o in sel], float); pl = np.array([o["place"] for o in sel], float)
        ew = np.array([o["pm"] for o in sel])
        return w, pl, ew
    a, b = m(sel_a), m(sel_b)
    w = np.concatenate([a[0], b[0]]); ew = np.concatenate([a[2], b[2]])
    idx = RNG.integers(0, len(w), size=(1000, len(w)))
    lo, hi = np.percentile(w[idx].sum(1) / ew[idx].sum(1), [2.5, 97.5])
    sur = "★" if (lo > 1 or hi < 1) and (a[0].sum() / a[2].sum() - 1) * (b[0].sum() / b[2].sum() - 1) > 0 else " "
    print(f"   {nom:<34} gagne {100 * a[0].mean():5.1f} % / {100 * b[0].mean():5.1f} %   placé {100 * a[1].mean():5.1f} % / {100 * b[1].mean():5.1f} %"
          f"   × cote {a[0].sum() / a[2].sum():.2f} / {b[0].sum() / b[2].sum():.2f} [{lo:.2f}-{hi:.2f}]{sur}   {len(a[0])}/{len(b[0])}")


def main():
    obs = charger()
    print(f"{len(obs)} chevaux avec corde · valeurs : recherche / contrôle · « × cote » = victoires réelles / attendues d'après la cote")

    T = [o for o in obs if o["groupe"] == "TROT" and o["auto"]]
    print(f"\n=== TROT AUTOSTART ({len(T)} chevaux) — par numéro derrière l'autostart")
    groupes = [("n°1", lambda c: c == 1), ("n°2-3", lambda c: c in (2, 3)), ("n°4-6", lambda c: 4 <= c <= 6),
               ("n°7-8", lambda c: c in (7, 8)), ("n°9", lambda c: c == 9), ("n°10-11 (2e ligne)", lambda c: c in (10, 11)),
               ("n°12-14 (2e ligne)", lambda c: 12 <= c <= 14), ("n°15 et plus", lambda c: c >= 15)]
    for nom, f in groupes:
        sa = [o for o in T if o["per"] == "A" and f(o["corde"])]; sb = [o for o in T if o["per"] == "B" and f(o["corde"])]
        if len(sa) >= 100 and len(sb) >= 50:
            ligne(nom, sa, sb)
    for d_nom, d in (("courte (< 2200 m)", lambda x: x < 2200), ("longue (≥ 2200 m)", lambda x: x >= 2200)):
        print(f"   — distance {d_nom}")
        for nom, f in (("1re ligne, n°1-3", lambda c: c <= 3), ("1re ligne, n°7-9", lambda c: 7 <= c <= 9), ("2e ligne (n°10+)", lambda c: c >= 10)):
            sa = [o for o in T if o["per"] == "A" and f(o["corde"]) and d(o["dist"])]
            sb = [o for o in T if o["per"] == "B" and f(o["corde"]) and d(o["dist"])]
            if len(sa) >= 100 and len(sb) >= 50:
                ligne("  " + nom, sa, sb)

    P = [o for o in obs if o["groupe"] == "PLAT"]
    print(f"\n=== PLAT ({len(P)} chevaux) — corde rapportée au nombre de partants")
    pos = [("intérieur (1er tiers)", lambda r: r < 1 / 3), ("milieu", lambda r: 1 / 3 <= r <= 2 / 3), ("extérieur (dernier tiers)", lambda r: r > 2 / 3)]
    for nom, f in pos:
        ligne(nom, [o for o in P if o["per"] == "A" and f(o["rel"])], [o for o in P if o["per"] == "B" and f(o["rel"])])
    for d_nom, d in (("sprint (< 1400 m)", lambda x: x < 1400), ("mile (1400-1900 m)", lambda x: 1400 <= x < 1900), ("tenue (≥ 1900 m)", lambda x: x >= 1900)):
        for n_nom, nf in (("8-11 partants", lambda n: n <= 11), ("12 partants et plus", lambda n: n >= 12)):
            print(f"   — {d_nom}, {n_nom}")
            for nom, f in pos[::2]:
                sa = [o for o in P if o["per"] == "A" and f(o["rel"]) and d(o["dist"]) and nf(o["n"])]
                sb = [o for o in P if o["per"] == "B" and f(o["rel"]) and d(o["dist"]) and nf(o["n"])]
                if len(sa) >= 100 and len(sb) >= 50:
                    ligne("  " + nom, sa, sb)

    # par hippodrome (plat) : écart intérieur - extérieur en % de places, recherche puis contrôle
    print("\n=== PLAT par hippodrome : % de places intérieur moins extérieur (≥ 150 chevaux de chaque côté en recherche)")
    ecarts = []
    for h in sorted({o["hippo"] for o in P}):
        r = {}
        for per in "AB":
            i = [o["place"] for o in P if o["hippo"] == h and o["per"] == per and o["rel"] < 1 / 3]
            e = [o["place"] for o in P if o["hippo"] == h and o["per"] == per and o["rel"] > 2 / 3]
            r[per] = (np.mean(i) - np.mean(e), len(i), len(e)) if i and e else None
        if r["A"] and r["B"] and min(r["A"][1:]) >= 150 and min(r["B"][1:]) >= 50:
            ecarts.append((h, r["A"][0], r["B"][0], r["A"][1] + r["A"][2], r["B"][1] + r["B"][2]))
    for h, a, b, na, nb in sorted(ecarts, key=lambda t: -t[1]):
        print(f"   {h:<28} {100 * a:+5.1f} pts → {100 * b:+5.1f} pts   ({na}/{nb})")
    if len(ecarts) >= 5:
        print(f"   corrélation recherche / contrôle entre hippodromes : {np.corrcoef([e[1] for e in ecarts], [e[2] for e in ecarts])[0, 1]:+.2f}"
              " (proche de +1 : l'avantage de la corde est propre à l'hippodrome et se répète ; proche de 0 : hasard)")
    print("\n★ = même sens sur les deux périodes et IC 95 % entièrement d'un côté de 1 : la foule se trompe à coup sûr")


if __name__ == "__main__":
    main()
