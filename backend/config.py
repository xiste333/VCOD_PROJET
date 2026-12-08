import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("DASHBOARD_DB", RACINE / "data" / "magasins.db"))
TTL_CACHE = 3600
