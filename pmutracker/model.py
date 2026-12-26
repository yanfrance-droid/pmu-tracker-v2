"""Modèle de probabilités de victoire : logit conditionnel (une course = un choix parmi N).

- Un modèle par groupe de disciplines (TROT, PLAT, OBSTACLE).
- Validation chronologique : apprentissage sur le passé, test sur des courses jamais vues.
- Le modèle n'est ADOPTÉ que s'il prédit mieux que le marché seul (log-vraisemblance sur le test,
  avec intervalle de confiance bootstrap). Sinon l'application affiche les probabilités du marché
  et le dit clairement.
"""
from __future__ import annotations

import json
import math
import os
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Optional

import numpy as np

from . import db
from .config import MODEL_DIR
from .features import (COLONNES, FEATURES, FEATURES_HISTORIQUE, VARIABLES_CORDE, VARIABLES_FERRURE, VARIABLES_SEXE, VARIABLES_VITESSE,
                       FeatureBuilder, load_history)

GROUPES = ("TROT", "PLAT", "OBSTACLE")
MIN_PARTANTS = 3


@dataclass
class Sample:
    course_id: str
    jour: str
    groupe: str
    pays: Optional[str]
    nums: list
    X: np.ndarray          # (n, d) variables brutes, dans l'ordre de COLONNES (FEATURES puis vitesse)
    cotes: np.ndarray      # cote finale (référence marché)
    gagnant: int           # index du gagnant
    sg: dict               # dividendes simple gagnant {num: div}
    sp: dict               # dividendes simple placé
    top3: tuple = ()       # numéros des 3 premiers (arrivée officielle)
    declares: int = 0      # chevaux déclarés, non-partants compris : fixe le nombre de places payées


def build_samples(con) -> list[Sample]:
    rap = defaultdict(lambda: {"SG": {}, "SP": {}})
    for r in con.execute("SELECT * FROM rapports WHERE type_pari IN ('SIMPLE_GAGNANT','SIMPLE_PLACE')"):
        k = "SG" if r["type_pari"] == "SIMPLE_GAGNANT" else "SP"
        try:
            rap[r["course_id"]][k][int(r["combinaison"])] = r["dividende_1e"]
        except ValueError:
            pass
    fb = FeatureBuilder()
    out: list[Sample] = []
    for c, ps in load_history(con):
        if not c["arrivee_definitive"]:
            continue
        actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
        cotes = {p["num"]: p["cote_finale"] for p in actifs if p.get("cote_finale") and p["cote_finale"] > 1.0}
        arr = json.loads(c["arrivee"] or "[]")
        ok = len(actifs) >= MIN_PARTANTS and len(cotes) == len(actifs) and arr and arr[0] in cotes
        if ok and c["groupe"] in GROUPES:
            feats = fb.features(c, ps, cotes)
            nums = [p["num"] for p in actifs]
            X = np.array([[feats[n][f] for f in COLONNES] for n in nums], dtype=float)
            out.append(Sample(c["course_id"], c["jour"], c["groupe"], c["pays"], nums, X,
                              np.array([cotes[n] for n in nums]), nums.index(arr[0]),
                              rap[c["course_id"]]["SG"], rap[c["course_id"]]["SP"], tuple(arr[:3]), len(ps)))
        fb.add_result(c, ps)
    return out


# ------------------------------------------------------------------ logit conditionnel

def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max()
    e = np.exp(z)
    return e / e.sum()


def fit(samples: list[Sample], cols: list[int], mu: np.ndarray, sd: np.ndarray, l2: float = 1.0) -> np.ndarray:
    d = len(cols)
    b = np.zeros(d)
    data = [((s.X[:, cols] - mu) / sd, s.gagnant) for s in samples]
    for _ in range(50):
        g = -l2 * b
        H = -l2 * np.eye(d)
        for X, y in data:
            p = _softmax(X @ b)
            mx = X.T @ p
            g += X[y] - mx
            H -= (X.T * p) @ X - np.outer(mx, mx)
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-7:
            break
    return b


def loglik_par_course(samples, cols, mu, sd, b) -> np.ndarray:
    return np.array([math.log(_softmax(((s.X[:, cols] - mu) / sd) @ b)[s.gagnant] + 1e-12) for s in samples])


def ll_marche(samples) -> np.ndarray:
    out = []
    for s in samples:
        p = (1 / s.cotes) / (1 / s.cotes).sum()
        out.append(math.log(p[s.gagnant] + 1e-12))
    return np.array(out)


def _standardise(samples, cols):
    allx = np.vstack([s.X[:, cols] for s in samples])
    mu = allx.mean(0)
    sd = allx.std(0)
    sd[sd < 1e-9] = 1.0
    return mu, sd


# ------------------------------------------------------------------ évaluation

RANGS = 4          # rangs du classement mesurés dans le Bilan (n°1 à n°4)


def rangs(test: list[Sample], probs: list[np.ndarray]) -> dict:
    """Pour chaque rang du classement (n°1 à n°4, par probabilité décroissante) : % de courses où ce cheval gagne et
    % où il finit dans les 3 premiers, sur des courses jamais vues. Plus la référence « au hasard »."""
    out = []
    for k in range(RANGS):
        g, pl = [], []
        for s, p in zip(test, probs):
            if len(p) <= k:
                continue
            i = int(np.argsort(-np.asarray(p), kind="stable")[k])
            g.append(i == s.gagnant)
            if s.top3:
                pl.append(s.nums[i] in s.top3)
        out.append({"rang": k + 1, "courses": len(g), "gagnant": float(np.mean(g)) if g else None,
                    "place": float(np.mean(pl)) if pl else None})
    hasard_g = [1 / len(s.nums) for s in test]
    hasard_p = [min(3, len(s.nums)) / len(s.nums) for s in test if s.top3]
    return {"rangs": out, "courses": len(test), "hasard_gagnant": float(np.mean(hasard_g)) if hasard_g else None,
            "hasard_place": float(np.mean(hasard_p)) if hasard_p else None}


SEUIL_SOUS_COTE, PROBA_MIN_SOUS_COTE = 1.15, 0.05
MISES_MIN_SOUS_COTE = 300          # en dessous, aucune conclusion possible


def sous_cotes(test: list[Sample], probs: list[np.ndarray]) -> dict:
    """Chevaux « sous-cotés » (chance × cote ≥ 1,15) sur des courses jamais vues : gagnent-ils autant qu'annoncé, et
    rapportent-ils ? Le badge n'est affiché que si le rendement est sûrement positif (IC 95 % > 0, ≥ 300 chevaux)."""
    reel, annonce, marche, gains = [], [], [], []
    for s, p in zip(test, probs):
        inv = 1 / s.cotes
        for i in np.flatnonzero((p * s.cotes >= SEUIL_SOUS_COTE) & (p >= PROBA_MIN_SOUS_COTE)):
            reel.append(i == s.gagnant)
            annonce.append(p[i])
            marche.append(inv[i] / inv.sum())
            if s.sg:
                gains.append(s.sg.get(s.nums[i], 0.0) - 1)
    n = len(reel)
    ic = _ic95(np.array(gains)) if len(gains) >= 2 else None
    return {"chevaux": n, "reel": float(np.mean(reel)) if n else None, "annonce": float(np.mean(annonce)) if n else None,
            "marche": float(np.mean(marche)) if n else None, "mises": len(gains),
            "rendement": float(np.mean(gains)) if gains else None, "ic95": list(ic) if ic else None,
            "prouve": bool(ic and ic[0] > 0 and len(gains) >= MISES_MIN_SOUS_COTE)}


def evaluate(test: list[Sample], probs: list[np.ndarray]) -> dict:
    """Mesures sur des courses jamais vues : taux de réussite, ROI, calibration."""
    res = {"courses": len(test)}
    def roi(pick_fn, key):
        st = ret = 0
        for s, p in zip(test, probs):
            div = s.sg if key == "SG" else s.sp
            if not div:
                continue
            k = pick_fn(s, p)
            if k is None:
                continue
            st += 1
            ret += div.get(s.nums[k], 0.0)
        return {"mises": st, "roi": (ret / st - 1) if st else None}
    top = lambda s, p: int(np.argmax(p))
    fav = lambda s, p: int(np.argmin(s.cotes))
    def value(s, p, seuil=SEUIL_SOUS_COTE):
        ev = p * s.cotes
        k = int(np.argmax(ev))
        return k if ev[k] >= seuil and p[k] >= PROBA_MIN_SOUS_COTE else None
    res["gagnant_modele"] = float(np.mean([int(np.argmax(p)) == s.gagnant for s, p in zip(test, probs)]))
    res["gagnant_favori"] = float(np.mean([int(np.argmin(s.cotes)) == s.gagnant for s in test]))
    res["roi_sg_modele"] = roi(top, "SG")
    res["roi_sg_favori"] = roi(fav, "SG")
    res["roi_sp_modele"] = roi(top, "SP")
    res["roi_sp_favori"] = roi(fav, "SP")
    res["roi_sg_value"] = roi(value, "SG")
    res["sous_cotes"] = sous_cotes(test, probs)
    res["rangs_modele"] = rangs(test, probs)
    res["rangs_favori"] = rangs(test, [1 / s.cotes for s in test])        # 1er favori = plus petite cote
    bins = [0, .05, .1, .2, .3, .5, 1.01]
    cal = []
    for lo, hi in zip(bins, bins[1:]):
        pts = [(p[i], i == s.gagnant) for s, p in zip(test, probs) for i in range(len(p)) if lo <= p[i] < hi]
        if pts:
            cal.append({"tranche": f"{int(lo*100)}-{int(min(hi,1)*100)} %", "n": len(pts),
                        "proba_moyenne": float(np.mean([a for a, _ in pts])), "frequence_reelle": float(np.mean([b for _, b in pts]))})
    res["calibration"] = cal
    return res


def _ic95(diff: np.ndarray) -> tuple[float, float]:
    rng = np.random.default_rng(0)
    boots = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(lo), float(hi)


# Variantes testées à chaque réentraînement, l'une après l'autre, en plus du calcul de base (FEATURES). Une variante
# n'est retenue que si elle bat le marché (IC > 0) ET fait mieux que le calcul retenu jusque-là, sur les mêmes courses
# jamais vues (IC de l'écart > 0) ; elle s'ajoute alors au calcul pour tester la suivante.
VARIANTES = {"TROT": (("vitesse", VARIABLES_VITESSE), ("corde", VARIABLES_CORDE), ("ferrure", VARIABLES_FERRURE))}
# Variantes de la note historique (sans la cote), testées de même à chaque réentraînement : retenue seulement si le gain
# de log-vraisemblance sur les courses jamais vues est sûr (IC 95 % > 0), sinon ignorée.
VARIANTES_HISTORIQUE = {g: (("sexe", VARIABLES_SEXE),) for g in ("TROT", "PLAT", "OBSTACLE")}


def _places_observees(samples: list[Sample], cols: list[int], m: Optional[dict], lambdas: Optional[list]) -> list:
    """Par course : chances de placé non corrigées (modèle `m` s'il est adopté, sinon cotes) et placés réels."""
    from . import arrivees
    out = []
    for s in samples:
        k = arrivees.nb_places_payees(s.declares or len(s.nums))
        if k < 2 or len(s.top3) < k or len(s.nums) <= k:
            continue
        if m:
            p = _softmax(((s.X[:, cols] - np.array(m["mu"])) / np.array(m["sd"])) @ np.array(m["coef"]))
        else:
            p = (1 / s.cotes) / (1 / s.cotes).sum()
        out.append((arrivees.places_exactes(p, lambdas, k), np.array([n in s.top3[:k] for n in s.nums], dtype=float)))
    return out


def train_and_validate(con, test_fraction: float = 0.3, verbose: bool = True) -> dict:
    samples = build_samples(con)
    samples.sort(key=lambda s: (s.jour, s.course_id))
    rapport = {"cree_le": time.strftime("%Y-%m-%d %H:%M"), "features": FEATURES, "groupes": {}}
    final = {}
    all_test, all_probs, all_ll_m, all_ll_k = [], [], [], []
    from . import arrivees
    rapport["arrivees"] = arrivees.calibrer(con)
    rapport["places"] = {}
    cols = list(range(len(FEATURES)))
    for g in GROUPES:
        S = [s for s in samples if s.groupe == g]
        if len(S) < 200:
            rapport["groupes"][g] = {"statut": "donnees_insuffisantes", "courses": len(S)}
            continue
        cut = int(len(S) * (1 - test_fraction))
        tr, te = S[:cut], S[cut:]
        llk = ll_marche(te)
        noms, gcols = list(FEATURES), cols
        mu, sd = _standardise(tr, gcols)
        b = fit(tr, gcols, mu, sd)
        llm = loglik_par_course(te, gcols, mu, sd, b)
        variantes = []
        for nom_v, ajout in VARIANTES.get(g, ()):   # ex. : la vitesse et la corde au trot, testées chaque lundi
            vnoms = noms + list(ajout)
            vcols = [COLONNES.index(f) for f in vnoms]
            vmu, vsd = _standardise(tr, vcols)
            vb = fit(tr, vcols, vmu, vsd)
            vll = loglik_par_course(te, vcols, vmu, vsd, vb)
            ic_marche, ic_apport = _ic95(vll - llk), _ic95(vll - llm)
            retenue = ic_marche[0] > 0 and ic_apport[0] > 0
            variantes.append({"nom": nom_v, "variables": list(ajout), "retenue": bool(retenue),
                              "apport": float((vll - llm).mean()), "ic95": list(ic_apport)})
            if retenue:
                noms, gcols, mu, sd, b, llm = vnoms, vcols, vmu, vsd, vb, vll
        diff = llm - llk
        lo, hi = _ic95(diff)
        probs = [_softmax(((s.X[:, gcols] - mu) / sd) @ b) for s in te]
        ev = evaluate(te, probs)
        adopte = bool(lo > 0)
        if variantes:
            ev["variantes"] = variantes
        ev.update({
            "statut": "adopte" if adopte else "non_adopte",
            "apprentissage": f"{tr[0].jour} → {tr[-1].jour} ({len(tr)} courses)",
            "test": f"{te[0].jour} → {te[-1].jour} ({len(te)} courses)",
            "gain_logvrais_par_course_vs_marche": float(diff.mean()),
            "ic95": [float(lo), float(hi)],
            "features": noms,
            "coefficients": {f: float(v) for f, v in zip(noms, b)},
            # modèle appris SANS les courses de test : sert à reconstituer le suivi passé sans tricher
            "validation": {"debut_test": te[0].jour, "mu": mu.tolist(), "sd": sd.tolist(), "coef": b.tolist(),
                           "features": noms},
        })
        rapport["groupes"][g] = ev
        all_test += te
        all_probs += probs
        all_ll_m.append(llm)
        all_ll_k.append(llk)
        # modèle final ré-entraîné sur toutes les données (seulement si adopté)
        if adopte:
            mu2, sd2 = _standardise(S, gcols)
            final[g] = {"mu": mu2.tolist(), "sd": sd2.tolist(), "coef": fit(S, gcols, mu2, sd2).tolist(), "features": noms}
        # chances de placé corrigées d'après les arrivées réelles, à partir des chances de gagner AFFICHÉES
        lam = (rapport["arrivees"].get(g) or {}).get("lambdas")
        val = ({"mu": mu, "sd": sd, "coef": b} if adopte else None)
        rapport["places"][g] = arrivees.calibrer_places(
            _places_observees(tr, gcols, val, lam), _places_observees(te, gcols, val, lam),
            _places_observees(S, gcols, final.get(g), lam), _ic95)
        if verbose:
            print(g, json.dumps({k: v for k, v in ev.items() if k not in ("calibration", "coefficients")}, ensure_ascii=False))
            print("PLACÉ", g, json.dumps(rapport["places"][g], ensure_ascii=False))
    if all_test:
        rapport["global"] = evaluate(all_test, all_probs)
    rapport["modeles"] = final
    rapport["historique"] = note_historique(samples, test_fraction, verbose)
    rapport["version"] = time.strftime("%Y%m%d-%H%M")
    return rapport


# ------------------------------------------------------------------ note historique (sans la cote)

def note_historique(samples: list[Sample], test_fraction: float = 0.3, verbose: bool = True) -> dict:
    """Modèle entraîné SANS la cote ni son mouvement : « ce que dit l'historique ».

    Toujours fourni (c'est un avis, pas un remplaçant du marché), avec son taux de réussite mesuré
    honnêtement sur les 30 % de courses les plus récentes, jamais vues à l'apprentissage, comparé au favori.
    """
    out = {"features": FEATURES_HISTORIQUE, "groupes": {}}
    for g in GROUPES:
        S = [s for s in samples if s.groupe == g]
        if len(S) < 200:
            out["groupes"][g] = {"statut": "donnees_insuffisantes", "courses": len(S)}
            continue
        cut = int(len(S) * (1 - test_fraction))
        tr, te = S[:cut], S[cut:]
        noms = list(FEATURES_HISTORIQUE)
        cols = [COLONNES.index(f) for f in noms]
        mu, sd = _standardise(tr, cols)
        b = fit(tr, cols, mu, sd)
        ll = loglik_par_course(te, cols, mu, sd, b)
        variantes = []
        for nom_v, ajout in VARIANTES_HISTORIQUE.get(g, ()):     # gardée seulement si sa plus-value est prouvée
            vnoms = noms + list(ajout)
            vcols = [COLONNES.index(f) for f in vnoms]
            vmu, vsd = _standardise(tr, vcols)
            vb = fit(tr, vcols, vmu, vsd)
            vll = loglik_par_course(te, vcols, vmu, vsd, vb)
            ic = _ic95(vll - ll)
            retenue = ic[0] > 0
            variantes.append({"nom": nom_v, "variables": list(ajout), "retenue": bool(retenue),
                              "apport": float((vll - ll).mean()), "ic95": list(ic)})
            if retenue:
                noms, cols, mu, sd, b, ll = vnoms, vcols, vmu, vsd, vb, vll
        top_h, top_f, plc_h, plc_f, top3_h_dans_top3 = [], [], [], [], []
        surprises = []                          # 1er de l'historique hors des 3 favoris du marché
        probs_h = []
        for s in te:
            p = _softmax(((s.X[:, cols] - mu) / sd) @ b)
            probs_h.append(p)
            kh, kf = int(np.argmax(p)), int(np.argmin(s.cotes))
            top_h.append(kh == s.gagnant)
            top_f.append(kf == s.gagnant)
            if s.top3:
                plc_h.append(s.nums[kh] in s.top3)
                plc_f.append(s.nums[kf] in s.top3)
            rang_marche = int((s.cotes < s.cotes[kh]).sum()) + 1
            if rang_marche > 3:
                surprises.append((kh == s.gagnant, s.nums[kh] in s.top3 if s.top3 else None))
        sp = [x for _, x in surprises if x is not None]
        mu2, sd2 = _standardise(S, cols)
        res = {
            "statut": "ok",
            "test": f"{te[0].jour} → {te[-1].jour} ({len(te)} courses)",
            "courses_test": len(te),
            "gagnant_historique": float(np.mean(top_h)),
            "gagnant_favori": float(np.mean(top_f)),
            "place_historique": float(np.mean(plc_h)) if plc_h else None,
            "place_favori": float(np.mean(plc_f)) if plc_f else None,
            "hors_favoris": {"courses": len(surprises),
                             "gagnant": float(np.mean([w for w, _ in surprises])) if surprises else None,
                             "place": float(np.mean(sp)) if sp else None},
            "mu": mu2.tolist(), "sd": sd2.tolist(), "coef": fit(S, cols, mu2, sd2).tolist(),
            "features": noms, "variantes": variantes,
            "rangs_historique": rangs(te, probs_h),
        }
        out["groupes"][g] = res
        if verbose:
            print("HISTORIQUE", g, json.dumps({k: v for k, v in res.items() if k not in ("mu", "sd", "coef")}, ensure_ascii=False))
    return out


def predict_historique(modele: Optional[dict], groupe: str, feats: dict[int, dict]) -> dict[int, float]:
    """Probabilités de victoire selon l'historique seul (sans la cote). {} si indisponible."""
    h = (modele or {}).get("historique") or {}
    m = h.get("groupes", {}).get(groupe) or {}
    if m.get("statut") != "ok" or not feats:
        return {}
    nums = list(feats)
    noms = m.get("features") or h["features"]           # liste propre au groupe ; repli : anciens modèles
    X = np.array([[feats[n].get(f, 0.0) for f in noms] for n in nums], dtype=float)
    p = _softmax(((X - np.array(m["mu"])) / np.array(m["sd"])) @ np.array(m["coef"]))
    return {n: float(p[i]) for i, n in enumerate(nums)}


# ------------------------------------------------------------------ persistance / prédiction

def save(rapport: dict, path: Optional[str] = None) -> str:
    path = path or os.path.join(MODEL_DIR, "modele_actif.json")
    hist = os.path.join(MODEL_DIR, f"modele_{rapport['version']}.json")
    for p in (hist, path):
        with open(p, "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False, indent=1)
    return path


def load(path: Optional[str] = None) -> Optional[dict]:
    path = path or os.path.join(MODEL_DIR, "modele_actif.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def predict(modele: Optional[dict], groupe: str, feats: dict[int, dict], cotes: dict[int, float]) -> dict[int, dict]:
    """Renvoie {num: {p_modele, p_marche}}. Sans modèle adopté : p_modele = None."""
    nums = list(feats)
    inv = np.array([1 / cotes[n] if cotes.get(n) else 0.0 for n in nums])
    if inv.sum() <= 0:          # aucune cote publiée : pas de probabilité (sinon tous égaux → classement 1, 2, 3…)
        return {n: {"p_marche": None, "p_modele": None} for n in nums}
    p_m = inv / inv.sum()
    out = {n: {"p_marche": float(p_m[i]), "p_modele": None} for i, n in enumerate(nums)}
    m = (modele or {}).get("modeles", {}).get(groupe)
    if m and all(cotes.get(n) for n in nums):
        X = np.array([[feats[n][f] for f in m.get("features") or modele["features"]] for n in nums])
        p = _softmax(((X - np.array(m["mu"])) / np.array(m["sd"])) @ np.array(m["coef"]))
        for i, n in enumerate(nums):
            out[n]["p_modele"] = float(p[i])
    return out


if __name__ == "__main__":
    with db.session() as con:
        r = train_and_validate(con)
    print("Modèle enregistré :", save(r))
