"""Statistiques historiques et variables explicatives, calculées SANS fuite d'information.

Règle d'or : pour une course du jour J, seules les courses des jours < J sont utilisées
(les statistiques sont mises à jour à la fin de chaque journée).

Les taux sont « rétrécis » vers une valeur a priori (lissage bayésien) : un jockey à 1 victoire
sur 1 course n'est pas présenté à 100 %.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from .parsing import parse_musique

# Liste ordonnée des variables utilisées par le modèle
FEATURES = [
    "log_p_marche",
    "h_nb", "h_victoire", "h_top3", "h_forme", "h_sans_histo",
    "h_jours_repos", "h_distance", "h_hippodrome", "h_incidents",
    "mus_forme", "mus_victoire", "mus_incidents", "mus_vide",
    "car_victoire", "car_podium", "gains_course",
    "j_victoire_90j", "e_victoire_90j", "jh_deja",
    "age", "poids", "recul", "corde", "d4", "d_partiel", "premier_d4", "mouvement_cote", "avis_pos", "avis_neg", "oeilleres",
]

DEFERRE_PARTIEL = {"DA", "DP", "PA-DP", "DA-PP"}
DEFERRE = {"D4"} | DEFERRE_PARTIEL


def premier_d4(ferrure_du_jour: Optional[str], ferrures_passees: list) -> bool:
    """Déferré des 4 pieds aujourd'hui, jamais vu D4 dans ses courses connues (au moins une connue)."""
    return ferrure_du_jour == "D4" and len(ferrures_passees) > 0 and "D4" not in ferrures_passees
# Variables "fondamentales" (sans le marché : ni la cote, ni son mouvement) → note historique
VARIABLES_MARCHE = ("log_p_marche", "mouvement_cote")
FEATURES_SANS_MARCHE = [f for f in FEATURES if f not in VARIABLES_MARCHE]
# Vitesse (trot) : meilleure réduction kilométrique des 5 dernières courses de l'année écoulée, comparée au lot.
# Seulement dans la note historique : elle l'améliore nettement sur des courses jamais vues, alors qu'elle n'apporte
# rien de sûr au calcul des chances avec la cote (outils/etude_vitesse_modele.py). Hors trot : constantes, sans effet.
VARIABLES_VITESSE = ["v_rang", "v_ecart", "v_sans"]
# Place derrière l'autostart (trot) : n°2-3 surjoués, n°4-6 sous-estimés, 2e ligne handicapée (outils/etude_corde.py).
# Référence : n°1 et n°7-8. Hors trot autostart : 0, sans effet.
VARIABLES_CORDE = ["ca_2_3", "ca_4_6", "ca_9", "ca_2e_ligne"]
# Ferrure (trot, outils/etude_deferrage.py) : « regarni » = ferré alors qu'il courait déferré à sa dernière course
# (très surjoué) ; « déferré jour J » = nouveau déferrage chez un entraîneur qui déferre peu (< 30 % de ses partants).
# Testées chaque lundi dans le calcul des chances (model.VARIANTES). Pas dans la note historique : elles ne l'améliorent
# pas (n°1 gagnant 28,3 → 28,3 %) ; leur effet est surtout une erreur de la foule, donc relatif à la cote.
VARIABLES_FERRURE = ["regarni", "def_jour_j"]
# Sexe : femelle courant contre des mâles ou des hongres (outils/test_plus_value.py : seul paramètre âge/poids/sexe à
# améliorer la note historique, en plat, de peu). Testée chaque lundi dans la note historique, discipline par discipline
# (model.VARIANTES_HISTORIQUE) : gardée seulement la semaine où sa plus-value est prouvée.
VARIABLES_SEXE = ["fem_males"]
FEATURES_HISTORIQUE = FEATURES_SANS_MARCHE + VARIABLES_VITESSE + VARIABLES_CORDE
COLONNES = FEATURES + VARIABLES_VITESSE + VARIABLES_CORDE + VARIABLES_FERRURE + VARIABLES_SEXE   # colonnes de model.Sample.X


def corde_autostart(course: dict, place_corde) -> Optional[int]:
    """Numéro derrière l'autostart (trot, départ autostart), sinon None."""
    if course.get("groupe") != "TROT" or course.get("depart_type") != "AUTOSTART" or not place_corde:
        return None
    return int(place_corde)


def shrink(succ: float, n: float, prior: float, k: float) -> float:
    return (succ + prior * k) / (n + k)


def perf_score(pos: Optional[int], n_partants: int) -> float:
    """1 = gagnant, 0 = dernier ou non classé."""
    if pos is None or n_partants <= 1:
        return 0.0
    return max(0.0, 1.0 - (pos - 1) / (n_partants - 1))


def musique_stats(m: Optional[str]) -> dict:
    perfs = parse_musique(m)[:6]
    if not perfs:
        return {"mus_forme": 0.0, "mus_victoire": 0.0, "mus_incidents": 0.0, "mus_vide": 1.0}
    w = [0.75 ** i / (1 + p.annees_avant) for i, p in enumerate(perfs)]
    def sc(p):
        if p.place is None:
            return 0.0
        return max(0.0, 1.0 - (p.place - 1) / 9.0)
    tw = sum(w)
    return {
        "mus_forme": sum(wi * sc(p) for wi, p in zip(w, perfs)) / tw,
        "mus_victoire": shrink(sum(p.gagne for p in perfs), len(perfs), 0.1, 3),
        "mus_incidents": shrink(sum(p.incident for p in perfs), len(perfs), 0.08, 3),
        "mus_vide": 0.0,
    }


@dataclass(slots=True)          # des centaines de milliers en mémoire : slots ≈ 2× plus léger
class Run:
    jour: date
    score: float
    gagne: bool
    top3: bool
    incident: bool
    distance: int
    groupe: str
    hippo: Optional[str]
    jockey: Optional[str]
    ferrure: Optional[str] = None
    red: Optional[int] = None        # réduction kilométrique (trot), en millièmes de seconde : 73800 = 1'13"8


@dataclass
class State:
    chevaux: dict = field(default_factory=lambda: defaultdict(lambda: deque(maxlen=30)))
    jockeys: dict = field(default_factory=lambda: defaultdict(deque))   # (jour, gagne)
    entraineurs: dict = field(default_factory=lambda: defaultdict(deque))
    # trot : par entraîneur, [jour, partants, dont déferrés] sur un an (une entrée par jour : peu de mémoire)
    entr_ferrure: dict = field(default_factory=lambda: defaultdict(deque))
    jour_courant: Optional[date] = None


def _reduction(v) -> Optional[int]:
    """Réduction kilométrique en millièmes de seconde (73800 = 1'13"8) ; None si absente ou aberrante."""
    try:
        x = int(v)
    except (TypeError, ValueError):
        return None
    return x if 60000 <= x <= 100000 else None


def _court(v):
    """Une seule copie en mémoire de chaque texte répété (jockey, hippodrome…) au lieu d'une par course."""
    return sys.intern(v) if isinstance(v, str) else v


def _rate_90j(dq: deque, jour: date) -> tuple[int, int]:
    while dq and (jour - dq[0][0]).days > 90:
        dq.popleft()
    return sum(g for _, g in dq), len(dq)


class FeatureBuilder:
    """Rejoue l'historique dans l'ordre chronologique."""

    def __init__(self):
        self.s = State()
        self._pending: list = []

    # -- mise à jour (appelée après chaque course, appliquée en fin de journée) --
    def add_result(self, course: dict, partants: list[dict]) -> None:
        jour = date.fromisoformat(course["jour"])
        n = sum(1 for p in partants if p.get("statut") != "NON_PARTANT")
        for p in partants:
            if p.get("statut") == "NON_PARTANT":
                continue
            pos = p.get("position")
            self._pending.append((jour, {k: _court(p.get(k)) for k in ("cheval_id", "jockey_key", "entraineur_key")}, Run(
                jour=jour, score=perf_score(pos, n), gagne=pos == 1, top3=pos is not None and pos <= 3,
                incident=pos is None, distance=course.get("distance") or 0, groupe=_court(course.get("groupe")),
                hippo=_court(course.get("hippodrome_code")), jockey=_court(p.get("jockey_key")),
                ferrure=_court(p.get("ferrure")), red=_reduction(p.get("red_km")))))

    def flush_before(self, jour: date) -> None:
        """Intègre les résultats des jours strictement antérieurs à `jour`."""
        keep = []
        for j, p, run in self._pending:
            if j < jour:
                if p.get("cheval_id"):
                    self.s.chevaux[p["cheval_id"]].append(run)
                if p.get("jockey_key"):
                    self.s.jockeys[p["jockey_key"]].append((j, run.gagne))
                if p.get("entraineur_key"):
                    self.s.entraineurs[p["entraineur_key"]].append((j, run.gagne))
                    if run.groupe == "TROT":
                        dq = self.s.entr_ferrure[p["entraineur_key"]]
                        d = int(run.ferrure in DEFERRE)
                        if dq and dq[-1][0] == j:
                            dq[-1][1] += 1
                            dq[-1][2] += d
                        else:
                            dq.append([j, 1, d])
                        while (j - dq[0][0]).days > 365:
                            dq.popleft()
            else:
                keep.append((j, p, run))
        self._pending = keep

    # -- variables pour une course --
    def features(self, course: dict, partants: list[dict], cotes: dict[int, float]) -> dict[int, dict]:
        jour = date.fromisoformat(course["jour"])
        self.flush_before(jour)
        actifs = [p for p in partants if p.get("statut") != "NON_PARTANT"]
        inv = {p["num"]: 1.0 / cotes[p["num"]] for p in actifs if cotes.get(p["num"])}
        tot = sum(inv.values()) or 1.0
        gains = [math.log1p((p.get("gains_carriere") or 0) / max(1, p.get("nb_courses") or 1)) for p in actifs]
        g_moy = sum(gains) / len(gains) if gains else 0.0
        hd = [p.get("handicap_distance") for p in actifs if p.get("handicap_distance")]
        hd_min = min(hd) if hd else None
        poids = [p["poids"] for p in actifs if p.get("poids")]
        p_moy = sum(poids) / len(poids) if poids else None
        dist = course.get("distance") or 0
        out: dict[int, dict] = {}
        for p, g in zip(actifs, gains):
            runs = list(self.s.chevaux.get(p.get("cheval_id"), ())) if p.get("cheval_id") else []
            nb = len(runs)
            f: dict[str, float] = {}
            f["log_p_marche"] = math.log(inv[p["num"]] / tot) if p["num"] in inv else math.log(0.02)
            f["h_nb"] = math.log1p(nb)
            f["h_sans_histo"] = 1.0 if nb == 0 else 0.0
            f["h_victoire"] = shrink(sum(r.gagne for r in runs), nb, 0.1, 4)
            f["h_top3"] = shrink(sum(r.top3 for r in runs), nb, 0.3, 4)
            recent = runs[-5:][::-1]
            if recent:
                w = [0.7 ** i for i in range(len(recent))]
                f["h_forme"] = sum(wi * r.score for wi, r in zip(w, recent)) / sum(w)
                f["h_jours_repos"] = math.log1p((jour - runs[-1].jour).days)
            else:
                f["h_forme"] = 0.5
                f["h_jours_repos"] = math.log1p(30)
            sd = [r.score for r in runs if dist and r.groupe == course.get("groupe") and abs(r.distance - dist) <= 0.12 * dist]
            f["h_distance"] = shrink(sum(sd), len(sd), f["h_forme"], 2)
            sh = [r.score for r in runs if r.hippo and r.hippo == course.get("hippodrome_code")]
            f["h_hippodrome"] = shrink(sum(sh), len(sh), f["h_forme"], 2)
            f["h_incidents"] = shrink(sum(r.incident for r in runs[-10:]), min(nb, 10), 0.08, 4)
            f.update(musique_stats(p.get("musique")))
            nc = p.get("nb_courses") or 0
            f["car_victoire"] = shrink(p.get("nb_victoires") or 0, nc, 0.1, 5)
            f["car_podium"] = shrink((p.get("nb_victoires") or 0) + (p.get("nb_2e") or 0) + (p.get("nb_3e") or 0), nc, 0.3, 5)
            f["gains_course"] = g - g_moy
            jw, jn = _rate_90j(self.s.jockeys[p["jockey_key"]], jour) if p.get("jockey_key") else (0, 0)
            f["j_victoire_90j"] = shrink(jw, jn, 0.1, 20)
            ew, en = _rate_90j(self.s.entraineurs[p["entraineur_key"]], jour) if p.get("entraineur_key") else (0, 0)
            f["e_victoire_90j"] = shrink(ew, en, 0.1, 20)
            f["jh_deja"] = 1.0 if p.get("jockey_key") and any(r.jockey == p["jockey_key"] for r in runs) else 0.0
            f["age"] = float(p.get("age") or 0)
            f["poids"] = (p["poids"] - p_moy) if (p.get("poids") and p_moy) else 0.0
            f["recul"] = ((p.get("handicap_distance") or hd_min or 0) - (hd_min or 0)) / 25.0 if hd_min else 0.0
            f["corde"] = float(p.get("place_corde") or 0) if course.get("groupe") == "PLAT" else 0.0
            f["d4"] = 1.0 if p.get("ferrure") == "D4" else 0.0
            f["d_partiel"] = 1.0 if p.get("ferrure") in DEFERRE_PARTIEL else 0.0
            meme_disc = [r.ferrure for r in runs if r.groupe == course.get("groupe")]
            f["premier_d4"] = 1.0 if premier_d4(p.get("ferrure"), meme_disc) else 0.0
            # cheval « joué » : cote actuelle plus basse que la cote de référence du PMU, ~30 min avant le départ (log, borné)
            ref, now = p.get("cote_reference"), cotes.get(p["num"])
            f["mouvement_cote"] = max(-2.0, min(2.0, math.log(ref / now))) if ref and now else 0.0
            f["avis_pos"] = 1.0 if (p.get("avis") or "") == "POSITIF" else 0.0
            f["avis_neg"] = 1.0 if (p.get("avis") or "") == "NEGATIF" else 0.0
            f["oeilleres"] = 1.0 if (p.get("oeilleres") or "SANS_OEILLERES") != "SANS_OEILLERES" else 0.0
            out[p["num"]] = f
        self._vitesse(course, actifs, jour, out)
        self._ferrure(course, actifs, jour, out)
        males = any(p.get("sexe") in ("M", "H") for p in actifs)
        for p in actifs:
            ca = corde_autostart(course, p.get("place_corde"))
            f = out[p["num"]]
            f["fem_males"] = 1.0 if p.get("sexe") == "F" and males else 0.0
            f["ca_2_3"] = 1.0 if ca in (2, 3) else 0.0
            f["ca_4_6"] = 1.0 if ca is not None and 4 <= ca <= 6 else 0.0
            f["ca_9"] = 1.0 if ca == 9 else 0.0
            f["ca_2e_ligne"] = 1.0 if ca is not None and ca >= 10 else 0.0
        return out

    def part_deferres(self, entraineur_key: Optional[str], jour: date) -> tuple[float, int]:
        """Trot : part des partants de l'entraîneur courus déferrés sur l'année écoulée, et leur nombre."""
        dq = self.s.entr_ferrure.get(entraineur_key) if entraineur_key else None   # .get : rien de créé
        n = nd = 0
        for j, a, b in dq or ():
            if 0 < (jour - j).days <= 365:
                n += a
                nd += b
        return (nd / n if n else 0.0), n

    def _ferrure(self, course: dict, actifs: list[dict], jour: date, out: dict[int, dict]) -> None:
        trot = course.get("groupe") == "TROT"
        for p in actifs:
            f = out[p["num"]]
            f["regarni"] = f["def_jour_j"] = 0.0
            if not trot or not p.get("cheval_id"):
                continue
            dq = self.s.chevaux.get(p["cheval_id"])
            runs = [r for r in (dq or ()) if r.groupe == "TROT"]
            if not runs:
                continue
            d_now, d_last = p.get("ferrure") in DEFERRE, runs[-1].ferrure in DEFERRE
            if d_last and not d_now:
                f["regarni"] = 1.0
            elif d_now and not d_last:
                part, n = self.part_deferres(p.get("entraineur_key"), jour)
                if n >= 20 and part < 0.30:
                    f["def_jour_j"] = 1.0

    def _vitesse(self, course: dict, actifs: list[dict], jour: date, out: dict[int, dict]) -> None:
        best = {}
        if course.get("groupe") == "TROT":
            for p in actifs:
                dq = self.s.chevaux.get(p.get("cheval_id")) if p.get("cheval_id") else None
                runs = [r for r in (dq or ()) if 0 < (jour - r.jour).days <= 365][-5:]
                t = [r.red for r in runs if r.red]
                if t:
                    best[p["num"]] = min(t)
        assez = len(best) >= 3
        med = sorted(best.values())[len(best) // 2] if assez else None
        ordre = sorted(best, key=lambda n: (best[n], n))
        rang = {n: i / max(1, len(ordre) - 1) for i, n in enumerate(ordre)}
        for n, f in out.items():
            if assez and n in best:
                f["v_rang"] = rang[n]                                         # 0 = le plus rapide du lot
                f["v_ecart"] = max(-3.0, min(3.0, (best[n] - med) / 1000))    # secondes au km / milieu du lot
                f["v_sans"] = 0.0
            else:
                f["v_rang"], f["v_ecart"] = 0.5, 0.0
                f["v_sans"] = 1.0 if course.get("groupe") == "TROT" else 0.0

    # -- résumé lisible pour l'interface --
    def resume_cheval(self, cheval_id: Optional[str], jour: date) -> dict:
        runs = list(self.s.chevaux.get(cheval_id, ())) if cheval_id else []
        return {
            "nb_courses_connues": len(runs),
            "dernieres": [{"jour": r.jour.isoformat(), "score": round(r.score, 2), "gagne": r.gagne,
                           "top3": r.top3, "incident": r.incident, "distance": r.distance, "hippodrome": r.hippo,
                           "ferrure": r.ferrure}
                          for r in runs[-5:][::-1]],
        }

    def taux_90j(self, key: Optional[str], jockey: bool, jour: date) -> dict:
        if not key:
            return {"victoires": 0, "courses": 0}
        dq = (self.s.jockeys if jockey else self.s.entraineurs)[key]
        w, n = _rate_90j(dq, jour)
        return {"victoires": w, "courses": n}


def load_history(con, jusqu_a: Optional[date] = None):
    """Itère (course, partants) dans l'ordre chronologique depuis la base.
    Lu jour par jour : seuls les partants d'une journée sont en mémoire à la fois (l'historique complet
    en dictionnaires dépassait plusieurs centaines de Mo). Même ordre et même contenu qu'une lecture globale."""
    filtre, args = "", []
    if jusqu_a:
        filtre = " AND jour < ?"
        args.append(jusqu_a.isoformat())
    jours = [r[0] for r in con.execute(
        "SELECT DISTINCT jour FROM courses WHERE course_id IN (SELECT DISTINCT course_id FROM partants)"
        + filtre + " ORDER BY jour", args)]
    for j in jours:
        courses = [dict(r) for r in con.execute(
            "SELECT * FROM courses WHERE jour = ? AND EXISTS (SELECT 1 FROM partants p WHERE p.course_id = courses.course_id)"
            " ORDER BY jour, depart_ts, reunion, course", (j,))]
        ids = sorted(c["course_id"] for c in courses)
        parts = defaultdict(list)
        for r in con.execute("SELECT * FROM partants WHERE course_id >= ? AND course_id <= ? ORDER BY rowid",
                             (ids[0], ids[-1])):
            parts[r["course_id"]].append(dict(r))
        for c in courses:
            yield c, parts.get(c["course_id"], [])


def build_state(con, jusqu_a: date) -> FeatureBuilder:
    fb = FeatureBuilder()
    jour = None
    for c, ps in load_history(con, jusqu_a):
        if c["jour"] != jour:                     # intégration au fil des jours : même résultat, moins de mémoire
            jour = c["jour"]
            fb.flush_before(date.fromisoformat(jour))
        if c["arrivee_definitive"]:
            fb.add_result(c, ps)
    fb.flush_before(jusqu_a)
    for dq in (*fb.s.jockeys.values(), *fb.s.entraineurs.values()):
        _rate_90j(dq, jusqu_a)                    # au-delà de 90 jours avant jusqu_a, plus jamais utilisé
    return fb
