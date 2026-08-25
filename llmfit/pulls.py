"""In-memory, progress-visible jobs for explicit local Ollama pulls."""

from __future__ import annotations

import re
import threading
import uuid
from collections.abc import Callable, Iterator

_MODEL_RE = re.compile(r"^[A-Za-z0-9._/-]+(?::[A-Za-z0-9._-]+)?$")


def valid_model_name(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 200 and bool(_MODEL_RE.fullmatch(value))


class PullManager:
    def __init__(self, stream_pull: Callable[[str], Iterator[dict]], max_terminal: int = 32):
        self._stream_pull = stream_pull
        self._max_terminal = max_terminal
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()

    def start(self, model: str) -> dict:
        if not valid_model_name(model):
            raise ValueError("Invalid Ollama model name")
        with self._lock:
            for job in self._jobs.values():
                if job["model"] == model and job["status"] in ("queued", "running"):
                    return dict(job)
            job_id = uuid.uuid4().hex
            job = {"id": job_id, "model": model, "status": "queued",
                   "message": "Queued", "total": 0, "completed": 0,
                   "percent": 0, "error": ""}
            self._jobs[job_id] = job
        threading.Thread(target=self._run, args=(job_id,), daemon=True).start()
        return dict(job)

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def _run(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job["status"] = "running"
            model = job["model"]
        try:
            for event in self._stream_pull(model):
                with self._lock:
                    job = self._jobs[job_id]
                    job["message"] = str(event.get("status", "Downloading"))[:200]
                    job["total"] = max(0, int(event.get("total", 0) or 0))
                    job["completed"] = max(0, int(event.get("completed", 0) or 0))
                    if job["total"]:
                        job["percent"] = min(100, round(job["completed"] / job["total"] * 100))
            with self._lock:
                self._jobs[job_id].update(status="complete", message="Download complete", percent=100)
        except Exception as exc:
            message = str(exc).splitlines()[0][:200] or "Download failed"
            with self._lock:
                self._jobs[job_id].update(status="error", message="Download failed", error=message)
        finally:
            self._trim()

    def _trim(self) -> None:
        with self._lock:
            terminal = [key for key, job in self._jobs.items()
                        if job["status"] in ("complete", "error")]
            for key in terminal[:-self._max_terminal]:
                self._jobs.pop(key, None)
