"""Chaque session de tests travaille dans un dossier de données temporaire (jamais data/)."""
import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="pmu_test_")
os.environ["PMU_DATA_DIR"] = _TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from pmutracker import db  # noqa: E402


@pytest.fixture()
def base():
    """Base vide et initialisée pour chaque test."""
    db.init()
    with db.session() as con:
        for t in ("courses", "partants", "rapports", "cotes_snapshots", "predictions", "sante", "meta",
                  "rapports_detail", "selections_figees"):
            con.execute(f"DELETE FROM {t}")
    return db.DB_PATH
