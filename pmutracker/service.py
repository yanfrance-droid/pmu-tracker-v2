"""Logique applicative : programme, vue d'une course (données + probabilités), prédictions figées."""
from __future__ import annotations

import json
import logging
import ctypes
import gc
import sys
import threading
import time
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np

from . import api, arrivees, conseils, db, ingest, model, parsing, potentiel, strategies
from .config import RAW_DIR
from .features import FeatureBuilder, build_state, corde_autostart, musique_stats
from .parsing import parse_musique

log = logging.getLogger("service")

_lock = threading.Lock()
_state_cache: dict = {}        # jour -> (vérifié_à, signature_base, FeatureBuilder, utilisé_à)
_build_lock = threading.Lock()  # un seul calcul de statistiques à la fois (≈ 150 Mo et 15 s chacun)
_live_cache: dict = {}         # course_id -> (ts, partants, egag)
_prog_cache: dict = {}         # jour -> ts dernier rafraîchissement
LIVE_TTL = 30
PROG_TTL_TODAY = 600
STATE_MAX = 3                 # jours de statistiques gardés en mémoire (≈ 100 Mo chacun avec 12 mois d'historique) : aujourd'hui, demain, un autre

# Appels au PMU faits pendant qu'une personne attend la page : courts, une seule nouvelle tentative.
# Le collecteur, lui, garde les tentatives longues (il n'est pas pressé). Activé par le serveur web.
APPELS_RAPIDES = False


def _pmu_kw() -> dict:
    return {"retries": 1, "timeout": 6.0} if APPELS_RAPIDES else {}


def now_ms() -> int:
    return int(time.time() * 1000)


# ------------------------------------------------------------------ programme

def ensure_programme(d: date, force: bool = False) -> None:
    """Télécharge/rafraîchit le programme du jour d et le charge en base."""
    today = date.today()
    fresh = time.time() - _prog_cache.get(d, 0) < (PROG_TTL_TODAY if d >= today else 10 ** 9)
    if not force and fresh and api.has_raw(RAW_DIR, d, "programme"):
        return
    if force or d >= today or not api.has_raw(RAW_DIR, d, "programme"):
        prog = api.programme(d, **_pmu_kw())
        api.save_raw(RAW_DIR, d, "programme", prog)
    with db.session() as con:
        prog = api.load_raw(RAW_DIR, d, "programme")
        for c in parsing.iter_courses(prog, d):
            ingest._upsert(con, "courses", c)
    _prog_cache[d] = time.time()


def programme_view(d: date) -> list[dict]:
    try:
        ensure_programme(d)
        erreur = None
    except api.PMUError as e:
        erreur = str(e)
    with db.session() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM courses WHERE jour=? ORDER BY reunion, course", (d.isoformat(),))]
        preds = {r["course_id"] for r in con.execute("SELECT course_id FROM predictions WHERE course_id LIKE ?", (d.strftime("%Y%m%d") + "%",))}
    reunions: dict = {}
    for c in rows:
        r = reunions.setdefault(c["reunion"], {"reunion": c["reunion"], "hippodrome": c["hippodrome"], "pays": c["pays"], "courses": []})
        r["courses"].append({
            "course_id": c["course_id"], "course": c["course"], "libelle": c["libelle"],
            "heure": time.strftime("%H:%M", time.localtime(c["depart_ts"] / 1000)) if c["depart_ts"] else "--:--",
            "depart_ts": c["depart_ts"], "discipline": parsing.DISCIPLINE_LABEL.get(c["discipline"], c["discipline"]),
            "distance": c["distance"], "partants": c["nb_partants"], "quinte": bool(c["quinte"]),
            "terminee": bool(c["arrivee_definitive"]), "prediction_figee": c["course_id"] in preds,
            "potentiel": potentiel.evaluer(c),
        })
    return {"erreur": erreur, "reunions": sorted(reunions.values(), key=lambda x: x["reunion"])}


# ------------------------------------------------------------------ état historique (cache)

def _signature(con, d: date) -> str:
    r = con.execute("SELECT COUNT(*), MAX(updated_at) FROM courses WHERE arrivee_definitive=1 AND jour < ?",
                    (d.isoformat(),)).fetchone()
    return f"{r[0]}|{r[1]}"


SIGNATURE_TTL = 300   # s : fréquence max de vérification (le collecteur tourne dans un autre processus)


def _jour_stats(d: date) -> date:
    """Les statistiques d'un jour à venir sont les mêmes que celles de demain (aucun résultat n'existe
    encore entre les deux) : on les partage au lieu de les recalculer pour chaque jour."""
    return min(d, date.today() + timedelta(days=1))


def _rendre_memoire() -> None:
    """Rend au système la mémoire libérée (sinon le processus garde sa taille maximale)."""
    gc.collect()
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except (OSError, AttributeError):
            pass


def state_for(d: date) -> FeatureBuilder:
    """Statistiques arrêtées à la veille de d (seuls les jours < d comptent), mises en cache.
    Le cache est reconstruit si l'historique antérieur à d a changé (rattrapage nocturne, amorçage).
    Au plus STATE_MAX jours en mémoire ; pendant un recalcul, les autres pages restent servies."""
    d = _jour_stats(d)
    while True:
        with _lock:
            hit = _state_cache.get(d)
            if hit and time.time() - hit[0] < SIGNATURE_TTL:
                _state_cache[d] = (*hit[:3], time.time())
                return hit[2]
            occupe = _build_lock.locked()
        if hit and occupe:
            return hit[2]                     # un calcul est en cours : la version précédente suffit en attendant
        with _build_lock:
            with _lock:                       # un autre appel a peut-être fait le travail pendant l'attente
                hit2 = _state_cache.get(d)
                if hit2 and time.time() - hit2[0] < SIGNATURE_TTL:
                    continue
            with db.session() as con:
                sig = _signature(con, d)
            if hit and hit[1] == sig:
                with _lock:
                    _state_cache[d] = (time.time(), sig, hit[2], time.time())
                return hit[2]
            with _lock:                       # place libérée AVANT le calcul : la mémoire reste bornée
                autres = sorted((k for k in _state_cache if k != d), key=lambda k: _state_cache[k][3])
                garder = STATE_MAX - (2 if d in _state_cache else 1)
                for k in autres[:max(0, len(autres) - garder)]:
                    del _state_cache[k]
            _rendre_memoire()
            with db.session() as con:
                fb = build_state(con, d)
            with _lock:
                _state_cache[d] = (time.time(), sig, fb, time.time())
            hit = hit2 = None                 # l'ancienne version peut être libérée
            _rendre_memoire()
            return fb


def invalidate_state() -> None:
    with _lock:
        _state_cache.clear()
    _rendre_memoire()


# ------------------------------------------------------------------ données d'une course

def _split_cid(cid: str) -> tuple[date, int, int]:
    d, r, c = cid.split("_")
    return datetime.strptime(d, "%Y%m%d").date(), int(r[1:]), int(c[1:])


def fetch_live(cid: str, force: bool = False) -> tuple[list[dict], float]:
    """Partants + cotes du moment (cache 30 s). Met à jour la table partants (hors résultat)."""
    d, r, c = _split_cid(cid)
    hit = _live_cache.get(cid)
    if hit and not force and time.time() - hit[0] < LIVE_TTL:
        return hit[1], hit[0]
    part = api.participants(d, r, c, **_pmu_kw())
    egag = api.cotes_en_ligne(d, r, c, **_pmu_kw())
    rows = parsing.parse_partants(part, egag, cid)
    with db.session() as con:
        for row in rows:
            ingest._upsert(con, "partants", row)
    ts = time.time()
    _live_cache[cid] = (ts, rows, egag)
    return rows, ts


def get_course(cid: str) -> Optional[dict]:
    with db.session() as con:
        r = con.execute("SELECT * FROM courses WHERE course_id=?", (cid,)).fetchone()
        return dict(r) if r else None


def get_partants_db(cid: str) -> list[dict]:
    with db.session() as con:
        return [dict(r) for r in con.execute("SELECT * FROM partants WHERE course_id=? ORDER BY num", (cid,))]


def _cotes(partants: list[dict]) -> dict[int, float]:
    return {p["num"]: p["cote_finale"] for p in partants
            if p.get("statut") != "NON_PARTANT" and p.get("cote_finale") and p["cote_finale"] > 1.0}


def _explications(p: dict, f: dict, fb: FeatureBuilder, jour: date) -> dict:
    hist = fb.resume_cheval(p.get("cheval_id"), jour)
    j = fb.taux_90j(p.get("jockey_key"), True, jour)
    e = fb.taux_90j(p.get("entraineur_key"), False, jour)
    points, alertes = [], []
    if hist["nb_courses_connues"]:
        last = hist["dernieres"]
        nbw = sum(x["gagne"] for x in last)
        nbp = sum(x["top3"] for x in last)
        points.append(f"{nbw} victoire(s), {nbp} podium(s) sur ses {len(last)} dernières courses connues")
        jours = (jour - date.fromisoformat(last[0]["jour"])).days
        if jours > 60:
            alertes.append(f"Pas couru depuis {jours} jours")
        else:
            points.append(f"Dernière course il y a {jours} jours")
        if sum(x["incident"] for x in last) >= 2:
            alertes.append("Plusieurs disqualifications/arrêts récents")
    else:
        alertes.append("Aucune course dans l'historique local (statistiques limitées)")
    if j["courses"] >= 10:
        points.append(f"Jockey/driver : {j['victoires']} victoire(s) sur {j['courses']} montes (90 j)")
    if e["courses"] >= 10:
        points.append(f"Entraîneur : {e['victoires']} victoire(s) sur {e['courses']} partants (90 j)")
    if f.get("premier_d4"):
        points.append("Déferré des 4 pieds pour la 1re fois (dans ses courses connues)")
    elif p.get("ferrure") == "D4":
        points.append("Déferré des 4 pieds")
    elif f.get("d_partiel"):
        points.append(f"Déferré partiel ({p['ferrure']})")
    if p.get("driver_change"):
        alertes.append("Changement de jockey/driver")
    if p.get("avis") == "POSITIF":
        points.append("Avis entraîneur positif")
    elif p.get("avis") == "NEGATIF":
        alertes.append("Avis entraîneur négatif")
    return {"points": points, "alertes": alertes, "historique": hist, "jockey_90j": j, "entraineur_90j": e}


def decode_musique(m: Optional[str]) -> list[str]:
    lettres = {"D": "Disqualifié", "A": "Arrêté", "T": "Tombé", "R": "Rétrogradé"}
    disc = {"a": "attelé", "m": "monté", "p": "plat", "h": "haies", "s": "steeple", "c": "cross"}
    out = []
    for x in parse_musique(m)[:8]:
        if x.place is None:
            lib = lettres.get(x.code, f"Non classé ({x.code})")
        elif x.place == 10:
            lib = "Au-delà de la 9e place"
        else:
            lib = "1er" if x.place == 1 else f"{x.place}e"
        suffixe = " — année précédente" if x.annees_avant == 1 else (f" — il y a {x.annees_avant} ans" if x.annees_avant > 1 else "")
        out.append(f"{lib} ({disc.get(x.discipline, x.discipline)}){suffixe}")
    return out


def course_view(cid: str, refresh: bool = False) -> dict:
    d, _, _ = _split_cid(cid)
    c = get_course(cid)
    if not c:
        ensure_programme(d)
        c = get_course(cid)
        if not c:
            raise KeyError(cid)
    terminee = bool(c["arrivee_definitive"])
    erreur = None
    maj = None
    partants = get_partants_db(cid)
    if not terminee or not partants:
        try:
            partants, maj = fetch_live(cid, force=refresh)
        except api.PMUError as e:
            erreur = f"Données PMU indisponibles : {e}"
    fb = state_for(d)
    cotes = _cotes(partants)
    feats = fb.features(c, partants, cotes) if partants else {}
    mod = model.load()
    probas = model.predict(mod, c["groupe"], feats, cotes) if feats else {}
    statut_modele = ((mod or {}).get("groupes", {}).get(c["groupe"], {}) or {}).get("statut", "absent")
    actifs_f = {n: f for n, f in feats.items() if n in {p["num"] for p in partants if p.get("statut") != "NON_PARTANT"}}
    p_hist = model.predict_historique(mod, c["groupe"], actifs_f)
    rang_hist = {n: i + 1 for i, n in enumerate(sorted(p_hist, key=lambda n: -p_hist[n]))}
    with db.session() as con:
        pr = con.execute("SELECT * FROM predictions WHERE course_id=?", (cid,)).fetchone()
        rap = [dict(r) for r in con.execute("SELECT type_pari, combinaison, dividende_1e FROM rapports WHERE course_id=? AND type_pari IN ('SIMPLE_GAGNANT','SIMPLE_PLACE','E_SIMPLE_GAGNANT','E_SIMPLE_PLACE')", (cid,))]
    sc_prouve = sous_cote_prouve(mod, c["groupe"])
    rapides = conseils.plus_rapides(partants, fb, d, c["groupe"])
    runners = []
    for p in partants:
        pr_ = probas.get(p["num"], {})
        cote = p.get("cote_finale")
        pm = pr_.get("p_modele")
        pk = pr_.get("p_marche")
        p_aff = pm if pm is not None else pk
        runners.append({
            "num": p["num"], "nom": p["nom"], "jockey": p["jockey"], "entraineur": p["entraineur"],
            "age": p["age"], "sexe": p["sexe"], "poids": p["poids"], "ferrure": p["ferrure"], "oeilleres": p["oeilleres"],
            "corde": p["place_corde"], "distance": p["handicap_distance"], "musique": p["musique"], "avis": p["avis"],
            "musique_decodee": decode_musique(p["musique"]),
            "non_partant": p["statut"] == "NON_PARTANT", "position": p["position"],
            "cote": cote, "cote_tabac": p["cote_finale_tabac"], "cote_reference": p["cote_reference"],
            "evolution_pct": round(100 * (cote / p["cote_reference"] - 1), 1) if cote and p.get("cote_reference") else None,
            "p_marche": pk, "p_modele": pm, "proba": p_aff,
            "p_historique": round(p_hist[p["num"]], 4) if p["num"] in p_hist else None,
            "rang_historique": rang_hist.get(p["num"]),
            "esperance": round(pm * cote, 2) if pm is not None and cote else None,
            "sous_cote": bool(sc_prouve and pm is not None and cote and pm * cote >= model.SEUIL_SOUS_COTE
                              and pm >= model.PROBA_MIN_SOUS_COTE),
            "explications": _explications(p, feats.get(p["num"], {}), fb, d) if p["statut"] != "NON_PARTANT" else None,
            "reperes": conseils.reperes(p, cote, fb, d, rapide=p["num"] in rapides,
                                        corde_auto=corde_autostart(c, p.get("place_corde")),
                                        regarni=feats.get(p["num"], {}).get("regarni") == 1.0,
                                        jour_j=feats.get(p["num"], {}).get("def_jour_j") == 1.0),
        })
    # places payées : d'après les chevaux déclarés, non-partants compris (règle PMU)
    places_payees = arrivees.nb_places_payees(len(partants))
    # chances d'être placé (Harville escompté, λ calibrés sur nos arrivées, puis correction si elle est prouvée)
    actifs = [r for r in runners if not r["non_partant"] and r["proba"]]
    if len(actifs) >= 2:
        pv = np.array([r["proba"] for r in actifs])
        pp = arrivees.probas_place(pv / pv.sum(), lambdas_pour(mod, c["groupe"]), places_payees,
                                   calibration_places(mod, c["groupe"]))
        for r, x in zip(actifs, pp):
            r["p_place"] = round(float(x), 4)
    for r in runners:
        r.setdefault("p_place", None)
    sans_cotes = not any(r["proba"] for r in runners if not r["non_partant"])
    runners.sort(key=lambda x: (x["non_partant"], -(x["proba"] or 0), -(x["p_historique"] or 0), x["num"]))
    # rang selon le marché, pour repérer les chevaux que l'historique aime mais que les parieurs délaissent
    par_cote = sorted([r for r in runners if not r["non_partant"] and r["cote"]], key=lambda r: r["cote"])
    for i, r in enumerate(par_cote):
        r["rang_marche"] = i + 1
    for r in runners:
        r.setdefault("rang_marche", None)
        r["delaisse"] = bool(r["rang_historique"] and r["rang_historique"] <= 3 and r["rang_marche"] and r["rang_marche"] > 5)
    classes = [r for r in runners if not r["non_partant"] and r["proba"]]
    for r in runners:
        r["role"] = strategies.role(r) if r in classes else None
    difficulte = strategies.difficulte(classes) if len(classes) >= 2 else None
    paris_proposes = arrivees.paris_proposes(json.loads(c["paris"] or "[]"))
    return {
        "course": {**{k: c[k] for k in ("course_id", "jour", "reunion", "course", "hippodrome", "pays", "libelle", "distance",
                                         "corde", "depart_type", "allocation", "terrain", "categorie", "conditions", "depart_ts")},
                   "discipline": parsing.DISCIPLINE_LABEL.get(c["discipline"], c["discipline"]), "groupe": c["groupe"],
                   "heure": time.strftime("%H:%M", time.localtime(c["depart_ts"] / 1000)) if c["depart_ts"] else None,
                   "terminee": terminee, "arrivee": json.loads(c["arrivee"] or "[]"), "quinte": bool(c["quinte"]),
                   "paris": json.loads(c["paris"] or "[]"),
                   "paris_proposes": paris_proposes, "places_payees": places_payees,
                   "potentiel": potentiel.evaluer(c), "difficulte": difficulte},
        "partants": runners,
        "modele": {"statut": statut_modele, "version": (mod or {}).get("version"),
                   "message": _message_modele(statut_modele)},
        "historique": _fiabilite_historique(mod, c["groupe"]),
        "prediction_figee": dict(pr) if pr else None,
        "rapports": rap,
        "sans_cotes": sans_cotes and not terminee,
        "conseil": conseils.conseil_course((difficulte or {}).get("voyant")) if not terminee else None,
        "pari_conseille": (conseils.pari_moins_perdant(runners, c["groupe"], places_payees, paris_proposes)
                           if not terminee and not sans_cotes else None),
        "cotes_mises_a_jour": datetime.fromtimestamp(maj).strftime("%H:%M:%S") if maj else None,
        "erreur": erreur,
    }


def selections_view(cid: str) -> dict:
    """Sélections par type de pari (comme l'appli d'origine), sur les probabilités affichées."""
    v = course_view(cid)
    classes = [r for r in v["partants"] if not r["non_partant"] and r["proba"]]
    mod, g = model.load(), v["course"]["groupe"]
    sels = strategies.selections(classes, v["course"]["paris_proposes"], v["course"]["quinte"], lambdas_pour(mod, g),
                                 places=v["course"]["places_payees"], calibration=calibration_places(mod, g))
    return {"course_id": cid, "difficulte": v["course"]["difficulte"], "selections": sels,
            "source": "modèle" if v["modele"]["statut"] == "adopte" else "cotes du marché"}


def lambdas_pour(mod: Optional[dict], groupe: str) -> list:
    return (((mod or {}).get("arrivees") or {}).get(groupe) or {}).get("lambdas") or arrivees.LAMBDAS_DEFAUT


def calibration_places(mod: Optional[dict], groupe: str) -> Optional[list]:
    """Correction des chances de placé, seulement si elle est prouvée pour la discipline (None sinon)."""
    return (((mod or {}).get("places") or {}).get(groupe) or {}).get("coef")


def sous_cote_prouve(mod: Optional[dict], groupe: str) -> bool:
    """Le badge « Sous-coté » promet un cheval qui paie plus que son risque : affiché seulement si c'est démontré."""
    g = ((mod or {}).get("groupes") or {}).get(groupe) or {}
    return bool((g.get("sous_cotes") or {}).get("prouve"))


def ticket_proba(cid: str, type_pari: str, nums: list[int]) -> dict:
    """Chances de gain d'un ticket, à partir des probabilités affichées pour la course."""
    if type_pari not in arrivees.TYPES:
        raise ValueError(f"Type de pari inconnu : {type_pari}")
    v = course_view(cid)
    act = [r for r in v["partants"] if not r["non_partant"] and r["proba"]]
    idx = {r["num"]: i for i, r in enumerate(act)}
    manquants = [n for n in nums if n not in idx]
    if manquants:
        return {"proba": None, "message": f"Cheval(aux) non partant(s) ou sans cote : {', '.join(map(str, manquants))}"}
    pv = np.array([r["proba"] for r in act])
    mod, g = model.load(), v["course"]["groupe"]
    res = arrivees.proba_ticket(pv / pv.sum(), [idx[n] for n in nums], type_pari, lambdas_pour(mod, g),
                                v["course"]["places_payees"], calibration_places(mod, g))
    res["propose"] = (type_pari in v["course"]["paris_proposes"]) if v["course"]["paris_proposes"] else None
    res["source"] = "modèle" if v["modele"]["statut"] == "adopte" else "cotes du marché"
    return res


def _fiabilite_historique(mod: Optional[dict], groupe: str) -> Optional[dict]:
    """Taux de réussite mesurés de la note historique (courses jamais vues), pour l'afficher honnêtement."""
    g = ((mod or {}).get("historique") or {}).get("groupes", {}).get(groupe) or {}
    if g.get("statut") != "ok":
        return None
    return {k: g.get(k) for k in ("test", "courses_test", "gagnant_historique", "gagnant_favori",
                                  "place_historique", "place_favori", "hors_favoris")}


def _message_modele(statut: str) -> str:
    if statut == "adopte":
        return "Chances calculées par l’appli (sa formule a fait mieux que les cotes sur des courses qu’elle n’avait jamais vues)."
    if statut == "non_adopte":
        return ("Chances tirées des cotes : pour cette discipline, la formule de l’appli n’a pas prouvé qu’elle faisait "
                "mieux. L’avis 📚 Historique reste indicatif.")
    return "Chances tirées des cotes (la formule de l’appli n’est pas encore calculée)."


# ------------------------------------------------------------------ prédiction figée (bilan)

def freeze_prediction(cid: str, minutes_avant: int) -> bool:
    """Enregistre UNE fois la prédiction avant le départ. Jamais réécrite."""
    c = get_course(cid)
    if not c or c["arrivee_definitive"]:
        return False
    if c["depart_ts"] and now_ms() > c["depart_ts"]:
        return False                                  # trop tard : on n'enregistre jamais après le départ
    with db.session() as con:
        if con.execute("SELECT 1 FROM predictions WHERE course_id=?", (cid,)).fetchone():
            return False
    v = course_view(cid, refresh=True)
    act = [r for r in v["partants"] if not r["non_partant"] and r["cote"]]
    if len(act) < 3:
        return False
    choix_modele = max(act, key=lambda r: r["proba"] or 0)["num"]
    choix_favori = min(act, key=lambda r: (r["cote"], r["num"]))["num"]
    # suivi des sous-cotés dans le Bilan : toujours figé, même quand le badge est masqué (c'est ce qui le prouvera ou non)
    vals = [r for r in act if r["esperance"] and r["esperance"] >= model.SEUIL_SOUS_COTE
            and (r["p_modele"] or 0) >= model.PROBA_MIN_SOUS_COTE]
    choix_value = max(vals, key=lambda r: r["esperance"])["num"] if vals else None
    probas = {r["num"]: {"p_modele": r["p_modele"], "p_marche": r["p_marche"], "cote": r["cote"]} for r in act}
    with db.session() as con:
        con.execute("INSERT OR IGNORE INTO predictions VALUES (?,?,?,?,?,?,?,?)",
                    (cid, now_ms(), minutes_avant, v["modele"]["version"] or "marche", json.dumps(probas),
                     choix_modele, choix_favori, choix_value))
    try:                                              # suivi de fiabilité des sélections par pari
        from . import suivi
        suivi.figer(v)
    except Exception as e:                            # jamais bloquant pour le pronostic figé
        log.warning("Sélections non figées pour %s : %s", cid, e)
    return True
