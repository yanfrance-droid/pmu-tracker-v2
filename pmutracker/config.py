"""Configuration centrale (surchargeable par variables d'environnement, ex. dans Docker)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("PMU_DATA_DIR", os.path.join(ROOT, "data"))
RAW_DIR = os.path.join(DATA_DIR, "raw")
DB_PATH = os.path.join(DATA_DIR, "pmu.db")
MODEL_DIR = os.path.join(DATA_DIR, "models")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
TZ = os.environ.get("TZ", "Europe/Paris")

# Instantanés de cotes avant départ (minutes avant l'heure prévue)
SNAPSHOT_MINUTES = (30, 10, 3)
# La prédiction "officielle" (bilan) est figée au dernier instantané avant le départ
FREEZE_MINUTES = 3

for _d in (DATA_DIR, RAW_DIR, MODEL_DIR, BACKUP_DIR):
    os.makedirs(_d, exist_ok=True)
