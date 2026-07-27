# sims/progress.py
import time
from threading import Lock
from typing import Dict, Any, Optional
from django.core.cache import cache

_progress_store: Dict[str, Dict[str, Any]] = {}
_lock = Lock()
DEFAULT_TTL = 3600
KEY = lambda jid: f"sims:job:{jid}"

def _merge(job_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    key = KEY(job_id)
    prev = cache.get(key, {})
    merged = {**prev, **data}
    if "status" not in merged:
        merged["status"] = "running"
    merged["updated_at"] = time.time()  # heartbeat: permite detectar runs colgados
    cache.set(key, merged, DEFAULT_TTL)
    return merged

def update(job_id: str, data: Dict[str, Any]) -> None:
    _merge(job_id, data)

def set_done(job_id: str, title: Optional[str] = None) -> None:
    payload = {"status": "done", "progress": 100}
    if title:
        payload["title"] = title
    _merge(job_id, payload)

def set_error(job_id: str, message: str, *, progress: Optional[int] = None) -> None:
    payload = {"status": "error", "error": message}
    if progress is not None:
        payload["progress"] = progress
    _merge(job_id, payload)

def get(job_id: str) -> Dict[str, Any]:
    return cache.get(KEY(job_id), {"status": "unknown"})

def clear(job_id: str) -> None:
    cache.delete(KEY(job_id))