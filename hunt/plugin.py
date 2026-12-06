"""Bridges to the hunter-skill plugin: board tokens and the ats.py scorer (imported, not copied)."""
import importlib.util
import json
from functools import lru_cache

from . import config


@lru_cache(maxsize=1)
def ats():
    if not config.ATS_PY.exists():
        raise RuntimeError(f"hunter-skill ats.py not found at {config.ATS_PY}; reinstall the hunter-skill plugin")
    spec = importlib.util.spec_from_file_location("hunter_ats", config.ATS_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@lru_cache(maxsize=1)
def terms():
    return ats().load_terms()


@lru_cache(maxsize=1)
def board_tokens():
    """company (lower) -> 'kind:token' for bundled + extra boards."""
    out = {}
    bundled = config.JOBS_PY.parent / "boards.json"
    if bundled.exists():
        data = json.loads(bundled.read_text())
        rows = data.get("boards", data) if isinstance(data, dict) else data
        for b in rows:
            if isinstance(b, dict) and b.get("company") and b.get("token"):
                out[b["company"].lower()] = f"{b.get('ats') or b.get('kind') or b.get('type')}:{b['token']}"
    for name, spec in config.EXTRA_BOARDS.items():
        out[name.lower()] = spec
    return out
