from datetime import date, timedelta

from pmutracker import api, collector
from pmutracker.config import RAW_DIR


def test_jours_manquants_ignore_ce_qui_est_archive(base):
    hier = date.today() - timedelta(days=1)
    api.save_raw(RAW_DIR, hier, "programme", {"programme": {"reunions": []}})
    manquants = collector.jours_manquants(3)
    assert hier not in manquants
    assert manquants == [date.today() - timedelta(days=2), date.today() - timedelta(days=3)]
