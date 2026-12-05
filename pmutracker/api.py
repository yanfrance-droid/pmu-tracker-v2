"""Client de l'API publique (non officielle) du PMU.

Principes :
- toutes les erreurs sont explicites (PMUError) : jamais de donnée silencieusement manquante ;
- rythme limité (pour ne pas se faire bloquer) et nouvelles tentatives avec attente croissante ;
- les réponses brutes peuvent être archivées (gzip) pour pouvoir tout recalculer plus tard.
"""
from __future__ import annotations

import gzip
import json
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import date
from typing import Any, Optional

BASE_URL = os.environ.get("PMU_BASE_URL", "https://turfinfo.api.pmu.fr/rest/client/60/programme")
USER_AGENT = "Mozilla/5.0 (compatible; pmu-tracker/2.0)"


class PMUError(Exception):
    """Erreur réseau ou format inattendu renvoyé par l'API PMU."""


class NotAvailable(PMUError):
    """La ressource n'existe pas (404/204), ex. pas de rapports pour une course étrangère."""


class RateLimiter:
    def __init__(self, per_second: float):
        self.interval = 1.0 / per_second
        self.lock = threading.Lock()
        self.next_t = 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t)
            self.next_t = t + self.interval
        delay = t - now
        if delay > 0:
            time.sleep(delay)


_limiter = RateLimiter(float(os.environ.get("PMU_RATE_PER_SECOND", "6")))


def date_pmu(d: date) -> str:
    """date -> 'JJMMAAAA' (format attendu par l'API)."""
    return d.strftime("%d%m%Y")


def get_json(url: str, retries: int = 3, timeout: float = 15.0) -> Any:
    last: Optional[Exception] = None
    for attempt in range(retries + 1):
        _limiter.wait()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 204:
                    raise NotAvailable(url)
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (204, 400, 404):
                raise NotAvailable(f"{e.code} {url}") from e
            last = e
        except NotAvailable:
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
            last = e
        if attempt < retries:
            time.sleep(min(30, 1.5 * 2 ** attempt))
    raise PMUError(f"Échec après {retries + 1} tentatives : {url} ({last})")


# ---- Endpoints -----------------------------------------------------------------

def programme(d: date, **kw) -> dict:
    data = get_json(f"{BASE_URL}/{date_pmu(d)}", **kw)
    if not isinstance(data, dict) or "programme" not in data:
        raise PMUError(f"Format inattendu du programme {d}")
    return data


def participants(d: date, r: int, c: int, **kw) -> dict:
    data = get_json(f"{BASE_URL}/{date_pmu(d)}/R{r}/C{c}/participants", **kw)
    if not isinstance(data, dict) or not isinstance(data.get("participants"), list):
        raise PMUError(f"Format inattendu des participants {d} R{r}C{c}")
    return data


def cotes_en_ligne(d: date, r: int, c: int, **kw) -> Optional[dict]:
    try:
        return get_json(f"{BASE_URL}/{date_pmu(d)}/R{r}/C{c}/rapports/E_SIMPLE_GAGNANT", **kw)
    except NotAvailable:
        return None


def rapports_definitifs(d: date, r: int, c: int) -> Optional[list]:
    try:
        return get_json(f"{BASE_URL}/{date_pmu(d)}/R{r}/C{c}/rapports-definitifs")
    except NotAvailable:
        return None


# ---- Archivage brut ------------------------------------------------------------

def raw_path(root: str, d: date, name: str) -> str:
    return os.path.join(root, d.strftime("%Y%m%d"), name + ".json.gz")


def save_raw(root: str, d: date, name: str, obj: Any) -> None:
    p = raw_path(root, d, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, p)


def load_raw(root: str, d: date, name: str) -> Any:
    p = raw_path(root, d, name)
    if not os.path.exists(p):
        raise FileNotFoundError(p)
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def has_raw(root: str, d: date, name: str) -> bool:
    return os.path.exists(raw_path(root, d, name))
