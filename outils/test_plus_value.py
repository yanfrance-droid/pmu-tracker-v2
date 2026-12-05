"""Plus-value de nouveaux paramètres : âge, poids porté, sexe, météo et terrain (et leur lien avec le déferrage).
Chaque groupe de variables est ajouté, seul, au calcul actuel puis à la note 📚 Historique (sans la cote) ; on mesure
sur les 30 % de courses les plus récentes, jamais vues à l'apprentissage, le gain de log-vraisemblance par course et
son IC 95 % (bootstrap). Plus-value prouvée = IC 95 % entièrement au-dessus de 0 ; sinon le paramètre est inutile.
Pour la note Historique on donne aussi le % de courses où son 1er est gagnant / placé.
Météo : prévision du PMU par réunion (archivée dans data/raw/*/programme.json.gz, pas encore enregistrée en base).
Sans fuite : l'historique d'un cheval (terrain, pluie) ne compte que ses courses des jours précédents.
Lecture seule. Usage : PYTHONPATH=. python outils/test_plus_value.py"""
import glob
import gzip
import json
import os
from collections import defaultdict

import numpy as np

from pmutracker import db, model
from pmutracker.features import COLONNES, DEFERRE, FEATURES, FEATURES_HISTORIQUE, VARIABLES_CORDE, load_history

PLUIE = {"P7", "P7d", "P8", "P8c", "P10", "P13", "P13a", "P18"}
LOURD = {"Collant", "Lourd", "Très lourd", "Très souple"}
BON = {"Bon", "Bon léger", "Léger", "Bon souple"}


def meteo():
    out = {}
    for f in glob.glob(os.path.join("data", "raw", "*", "programme.json.gz")):
        d = json.load(gzip.open(f))
        jour = os.path.basename(os.path.dirname(f))
        jour = f"{jour[:4]}-{jour[4:6]}-{jour[6:]}"
        for r in d["programme"]["reunions"]:
            m = r.get("meteo") or {}
            out[jour, r.get("numOfficiel")] = (m.get("nebulositeCode") in PLUIE, m.get("temperature"))
    return out


def variables():
    """(course_id, num) → dict des nouvelles variables, calculées sans fuite."""
    met = meteo()
    hist = defaultdict(lambda: {"lourd": [0, 0], "bon": [0, 0], "psf": [0, 0], "pluie": [0, 0], "sec": [0, 0]})
    pending, jour_cour, out = [], None, {}
    with db.session() as con:
        for c, ps in load_history(con):
            if c["jour"] != jour_cour:
                for cles, p in pending:
                    pl = int(p.get("position") is not None and p["position"] <= 3)
                    for k in cles:
                        hist[p["cheval_id"]][k][0] += 1
                        hist[p["cheval_id"]][k][1] += pl
                pending, jour_cour = [], c["jour"]
            g = c.get("groupe")
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            pluie, temp = met.get((c["jour"], c.get("reunion")), (None, None))
            t = (c.get("terrain") or "").strip()
            sol = "psf" if t.upper().startswith("PSF") else "lourd" if t in LOURD else "bon" if t in BON else None
            cles = [k for k in (sol, "pluie" if pluie else "sec" if pluie is False else None) if k]
            sexes = {p.get("sexe") for p in actifs}
            ages = [p["age"] for p in actifs if p.get("age")]
            poids = [p["poids"] for p in actifs if p.get("poids")]
            pm = np.mean(poids) if len(poids) >= 6 else None
            for p in actifs:
                a = p.get("age")
                autres = list(ages)
                if a in autres:
                    autres.remove(a)
                h = hist[p["cheval_id"]] if p.get("cheval_id") else None
                defer = p.get("ferrure") in DEFERRE
                v = {
                    "vieux": float(bool(a) and ((g == "TROT" and bool(autres) and a > max(autres)) or (g == "PLAT" and a >= 8))),
                    "leger": float(g == "PLAT" and pm is not None and bool(p.get("poids")) and p["poids"] - pm <= -2),
                    "fem_males": float(p.get("sexe") == "F" and bool(sexes & {"M", "H"})),
                    # déferrage et météo (trot)
                    "def_pluie": float(g == "TROT" and defer and pluie is True),
                    "def_froid": float(g == "TROT" and defer and temp is not None and temp <= 5),
                    "def_chaud": float(g == "TROT" and defer and temp is not None and temp >= 25),
                }
                # aptitude du cheval au terrain / à la pluie du jour (déjà placé, ou jamais placé en ≥ 2 essais)
                for k in ("lourd", "psf", "bon", "pluie"):
                    jour_k = (sol == k) if k != "pluie" else (pluie is True)
                    n, pl = h[k] if h else (0, 0)
                    v[f"apte_{k}"] = float(jour_k and pl >= 1)
                    v[f"inapte_{k}"] = float(jour_k and n >= 2 and pl == 0)
                out[c["course_id"], p["num"]] = v
            if c["arrivee_definitive"]:
                pending += [(cles, p) for p in actifs if p.get("cheval_id")]
    return out


GROUPES_TEST = {
    "Vieux cheval": ["vieux"],
    "Poids léger (plat)": ["leger"],
    "Femelle face aux mâles": ["fem_males"],
    "Déferré sous la pluie / par froid / par chaleur": ["def_pluie", "def_froid", "def_chaud"],
    "Aptitude au terrain lourd": ["apte_lourd", "inapte_lourd"],
    "Aptitude à la PSF (plat)": ["apte_psf", "inapte_psf"],
    "Aptitude au bon terrain": ["apte_bon", "inapte_bon"],
    "Aptitude à la pluie": ["apte_pluie", "inapte_pluie"],
}


def main():
    with db.session() as con:
        samples = model.build_samples(con)
    samples.sort(key=lambda s: (s.jour, s.course_id))
    V = variables()
    noms_v = sorted({k for d in V.values() for k in d})
    for s in samples:
        extra = np.array([[V.get((s.course_id, n), {}).get(k, 0.0) for k in noms_v] for n in s.nums])
        s.X = np.hstack([s.X, extra])
    tous = COLONNES + noms_v
    actif = model.load() or {}
    for g in ("TROT", "PLAT", "OBSTACLE"):
        S = [s for s in samples if s.groupe == g]
        cut = int(len(S) * 0.7)
        tr, te = S[:cut], S[cut:]
        base = (actif.get("groupes", {}).get(g, {}).get("features")) or FEATURES
        print(f"\n=== {g} — {len(tr)} courses d'apprentissage, {len(te)} de test ({te[0].jour} → {te[-1].jour})")
        for titre, base_noms in (("Calcul des chances (avec la cote)", list(base)), ("Note 📚 Historique (sans la cote)", list(FEATURES_HISTORIQUE))):
            cols = [tous.index(f) for f in base_noms]
            mu, sd = model._standardise(tr, cols)
            b = model.fit(tr, cols, mu, sd)
            ll0 = model.loglik_par_course(te, cols, mu, sd, b)
            p0 = [model._softmax(((s.X[:, cols] - mu) / sd) @ b) for s in te]
            w0 = np.mean([int(np.argmax(p)) == s.gagnant for p, s in zip(p0, te)])
            pl0 = np.mean([s.nums[int(np.argmax(p))] in s.top3 for p, s in zip(p0, te)])
            print(f"  {titre} : 1er gagnant {100 * w0:.1f} %, placé {100 * pl0:.1f} %")
            for nom, ajout in GROUPES_TEST.items():
                vc = cols + [tous.index(f) for f in ajout]
                presents = sum(float(s.X[:, tous.index(f)].sum()) for s in tr for f in ajout)
                if presents < 100:
                    continue
                vmu, vsd = model._standardise(tr, vc)
                vb = model.fit(tr, vc, vmu, vsd)
                vll = model.loglik_par_course(te, vc, vmu, vsd, vb)
                lo, hi = model._ic95(vll - ll0)
                pv = [model._softmax(((s.X[:, vc] - vmu) / vsd) @ vb) for s in te]
                w = np.mean([int(np.argmax(p)) == s.gagnant for p, s in zip(pv, te)])
                pl = np.mean([s.nums[int(np.argmax(p))] in s.top3 for p, s in zip(pv, te)])
                coefs = ", ".join(f"{f} {c:+.2f}" for f, c in zip(ajout, vb[len(cols):]))
                verdict = "PLUS-VALUE PROUVÉE" if lo > 0 else "inutile"
                print(f"    {nom:<50} gain {(vll - ll0).mean():+.4f} [{lo:+.4f}; {hi:+.4f}] → {verdict:<18}"
                      f" 1er gagnant {100 * w:.1f} %, placé {100 * pl:.1f} %   ({coefs})")


if __name__ == "__main__":
    main()
