"""Transformation des réponses brutes PMU en enregistrements structurés.

Corrige les défauts relevés par l'audit :
- gains de l'année conservés (A04) ; 2e et 3e places lues dans leurs propres champs (A05) ;
- musique lue token par token, toutes disciplines et toutes lettres (A06) ;
- identifiant unique du cheval (idCheval) et noms normalisés (A07, A12) ;
- toutes les ferrures reconnues (A15).
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

GROUPE = {"ATTELE": "TROT", "MONTE": "TROT", "PLAT": "PLAT",
          "HAIE": "OBSTACLE", "STEEPLECHASE": "OBSTACLE", "CROSS": "OBSTACLE"}
DISCIPLINE_LABEL = {"ATTELE": "Trot attelé", "MONTE": "Trot monté", "PLAT": "Plat", "HAIE": "Haies",
                    "STEEPLECHASE": "Steeple-chase", "CROSS": "Cross-country"}

FERRURE = {
    "DEFERRE_ANTERIEURS_POSTERIEURS": "D4",
    "DEFERRE_ANTERIEURS": "DA",
    "DEFERRE_POSTERIEURS": "DP",
    "PROTEGE_ANTERIEURS_DEFERRRE_POSTERIEURS": "PA-DP",
    "PROTEGE_ANTERIEURS_DEFERRE_POSTERIEURS": "PA-DP",
    "PROTEGE_POSTERIEURS_DEFERRRE_ANTERIEURS": "DA-PP",
    "PROTEGE_POSTERIEURS_DEFERRE_ANTERIEURS": "DA-PP",
    "DEFERRE_ANTERIEURS_PROTEGE_POSTERIEURS": "DA-PP",
    "PROTEGE_ANTERIEURS_POSTERIEURS": "P4",
    "PROTEGE_ANTERIEURS": "PA",
    "PROTEGE_POSTERIEURS": "PP",
    "REFERRE_ANTERIEURS_POSTERIEURS": "R4",
}


def course_id(d: date, r: int, c: int) -> str:
    return f"{d.strftime('%Y%m%d')}_R{r}_C{c}"


def normalise_nom(nom: Optional[str]) -> Optional[str]:
    """'C.DEMURO', 'C. DEMURO', 'c demuro' -> 'C DEMURO' ; suppression des accents et du suffixe (S)."""
    if not nom:
        return None
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^A-Z0-9' &-]", " ", s.replace(".", " "))
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


# --------------------------------------------------------------------------- musique

@dataclass
class Perf:
    place: Optional[int]     # 1..9 ; 10 = "0" (au-delà de 9e) ; None = non classé (D, A, T, R...)
    code: str                # chiffre ou lettre d'origine
    discipline: str          # a, m, p, h, s, c
    annees_avant: int        # 0 = année en cours de la musique, 1 = année précédente...

    @property
    def gagne(self) -> bool:
        return self.place == 1

    @property
    def podium(self) -> bool:
        return self.place is not None and self.place <= 3

    @property
    def incident(self) -> bool:
        return self.place is None


_TOKEN = re.compile(r"\((\d{2})\)|(\d{1,2}|[A-Z])([a-z])")


def parse_musique(m: Optional[str]) -> list[Perf]:
    """Lit la musique de la plus récente à la plus ancienne ; '(25)' marque le changement d'année."""
    if not m or m.strip() in ("-", ""):
        return []
    perfs: list[Perf] = []
    annees = 0
    for yr, code, disc in _TOKEN.findall(m.replace(" ", "")):
        if yr:
            annees += 1
            continue
        if code.isdigit():
            n = int(code)
            place = 10 if n == 0 else n
        else:
            place = None
        perfs.append(Perf(place=place, code=code, discipline=disc, annees_avant=annees))
    return perfs


# --------------------------------------------------------------------------- course

def _depart_type(c: dict) -> Optional[str]:
    txt = (c.get("conditions") or "").upper()
    if "AUTOSTART" in txt or "AUTO-START" in txt:
        return "AUTOSTART"
    if "VOLTE" in txt:
        return "VOLTE"
    return None


def parse_course(c: dict, r: dict, d: date) -> dict:
    disc = str(c.get("discipline") or "").upper()
    rn = r.get("numOfficiel")
    cn = c.get("numOrdre")
    ordre = c.get("ordreArrivee") or []
    arrivee = [n for g in ordre if isinstance(g, list) for n in g]
    pen = c.get("penetrometre") or {}
    return dict(
        course_id=course_id(d, rn, cn), jour=d.isoformat(), reunion=rn, course=cn,
        hippodrome=(r.get("hippodrome") or {}).get("libelleCourt"),
        hippodrome_code=(r.get("hippodrome") or {}).get("code"),
        pays=(r.get("pays") or {}).get("code"),
        libelle=c.get("libelle"), depart_ts=c.get("heureDepart"),
        discipline=disc, specialite=c.get("specialite"), groupe=GROUPE.get(disc, "AUTRE"),
        distance=int(c.get("distance") or 0), corde=c.get("corde"), depart_type=_depart_type(c),
        allocation=int(c.get("montantPrix") or 0), nb_partants=int(c.get("nombreDeclaresPartants") or 0),
        categorie=c.get("categorieParticularite"), conditions=c.get("conditions"),
        terrain=pen.get("intitule"),
        quinte=int(any(p.get("typePari") in ("QUINTE_PLUS", "E_QUINTE_PLUS") for p in c.get("paris", []))
                   or bool(c.get("evenement"))),      # même règle que l'appli d'origine
        paris=json.dumps(sorted({p.get("typePari") for p in c.get("paris", []) if p.get("typePari")})),
        statut=c.get("statut"), arrivee=json.dumps(arrivee),
        arrivee_definitive=int(bool(c.get("arriveeDefinitive"))),
        updated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def iter_courses(prog: dict, d: date):
    for r in prog["programme"].get("reunions", []):
        for c in r.get("courses", []):
            yield parse_course(c, r, d)


# --------------------------------------------------------------------------- partants

def _num(x: Any) -> Optional[float]:
    return float(x) if isinstance(x, (int, float)) else None


def cotes_en_ligne(egag: Optional[dict]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for it in (egag or {}).get("rapportsParticipant", []) or []:
        n = it.get("numPmu")
        if n is not None:
            out[n] = {"direct": _num(it.get("rapportDirect")), "ref": _num(it.get("rapportReference"))}
    return out


def parse_partants(part: dict, egag: Optional[dict], cid: str) -> list[dict]:
    en_ligne = cotes_en_ligne(egag)
    rows = []
    for p in part.get("participants", []):
        n = p.get("numPmu")
        g = p.get("gainsParticipant") or {}
        dr = (p.get("dernierRapportDirect") or {}).get("rapport")
        rf = (p.get("dernierRapportReference") or {}).get("rapport")
        el = en_ligne.get(n, {})
        poids_raw = p.get("handicapPoids") or p.get("poidsConditionMonte")
        pos = p.get("ordreArrivee")
        rows.append(dict(
            course_id=cid, num=n, cheval_id=p.get("idCheval") or normalise_nom(p.get("nom")),
            nom=(p.get("nom") or "").strip(), age=p.get("age"),
            sexe={"MALES": "M", "FEMELLES": "F", "HONGRES": "H"}.get(p.get("sexe"), p.get("sexe")),
            jockey=p.get("driver"), jockey_key=normalise_nom(p.get("driver")),
            entraineur=p.get("entraineur"), entraineur_key=normalise_nom(p.get("entraineur")),
            proprietaire=p.get("proprietaire"), ecurie=p.get("ecurie"),
            musique=p.get("musique"), ferrure=FERRURE.get(p.get("deferre") or "", None),
            oeilleres=p.get("oeilleres"),
            poids=(poids_raw / 10.0) if isinstance(poids_raw, (int, float)) and poids_raw > 0 else None,
            place_corde=p.get("placeCorde"), handicap_distance=p.get("handicapDistance"),
            handicap_valeur=_num(p.get("handicapValeur")), avis=p.get("avisEntraineur"),
            driver_change=int(bool(p.get("driverChange"))), statut=p.get("statut"),
            nb_courses=p.get("nombreCourses"), nb_victoires=p.get("nombreVictoires"),
            nb_places=p.get("nombrePlaces"), nb_2e=p.get("nombrePlacesSecond"), nb_3e=p.get("nombrePlacesTroisieme"),
            gains_carriere=(g.get("gainsCarriere") or 0) / 100 if g else None,
            gains_annee=(g.get("gainsAnneeEnCours") or 0) / 100 if g else None,
            cote_finale=el.get("direct") if el.get("direct") is not None else _num(dr),
            cote_finale_tabac=_num(dr), cote_reference=el.get("ref") if el.get("ref") is not None else _num(rf),
            position=pos if isinstance(pos, int) and pos > 0 else None,
            incident=p.get("incident"), red_km=p.get("reductionKilometrique") and str(p.get("reductionKilometrique")),
        ))
    return rows


def parse_rapports(defs: Optional[list], cid: str) -> list[dict]:
    rows = []
    for b in defs or []:
        t = b.get("typePari")
        for x in b.get("rapports", []) or []:
            div = x.get("dividendePourUnEuro")
            if div is None or x.get("combinaison") is None:
                continue
            rows.append(dict(course_id=cid, type_pari=t, combinaison=str(x["combinaison"]), dividende_1e=div / 100.0))
    return rows


def parse_rapports_detail(defs: Optional[list], cid: str) -> list[dict]:
    """Tous les rapports payés (ordre, désordre, bonus, Multi en 4…7), sans en écraser aucun."""
    rows = []
    for b in defs or []:
        if b.get("rembourse"):
            continue
        t = b.get("typePari")
        for i, x in enumerate(b.get("rapports", []) or []):
            div = x.get("dividendePourUnEuro")
            if div is None or x.get("combinaison") is None:
                continue
            rows.append(dict(course_id=cid, type_pari=t, rang=int(x.get("rangCombinaisonPayable") or i + 1),
                             libelle=x.get("libelle"), combinaison=str(x["combinaison"]), dividende_1e=div / 100.0))
    return rows


def depart_local(ts_ms: Optional[int], tz_offset_ms: int = 0) -> Optional[str]:
    if not ts_ms:
        return None
    return datetime.fromtimestamp(ts_ms / 1000, tz=timezone(timedelta(milliseconds=tz_offset_ms))).strftime("%H:%M")
