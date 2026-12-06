import os
from pathlib import Path

# hunt.config reads the fit profile at import time; pin it so tests never depend on private/facts.json.
os.environ.setdefault("HUNT_FACTS", str(Path(__file__).parent / "fixtures" / "hunt_facts.json"))
