"""Job storage (the filesystem) and the single background worker that runs pipelines."""

from __future__ import annotations

import hashlib
import logging
import shutil
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from app.fileio import read_json, write_json
from app.paths import JobPaths
from app.pipeline.engines import Engines
from app.pipeline.errors import PipelineError
from app.pipeline.run import detected, run_part, run_shared

log = logging.getLogger(__name__)

SharedState = Literal[
    "queued", "decoding", "separating", "detecting", "tracking_beats", "done", "failed"
]
PartState = Literal["queued", "isolating", "transcribing", "notating", "done", "failed"]
TERMINAL = {"done", "failed"}


class SharedStatus(BaseModel):
    state: SharedState = "queued"
    error: str | None = None
    detected: dict[str, bool] | None = None  # instrument -> playing; set once state is done


class PartStatus(BaseModel):
    state: PartState = "queued"
    error: str | None = None
    meta: dict[str, Any] | None = None


class JobStatus(BaseModel):
    filename: str
    shared: SharedStatus = SharedStatus()
    parts: dict[str, PartStatus] = {}


def job_id_for(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()[:16]


class JobStore:
    """One directory per job under `root`. Status writes are serialized by a lock."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def paths(self, job_id: str) -> JobPaths:
        return JobPaths(self.root / job_id)

    def exists(self, job_id: str) -> bool:
        return self.paths(job_id).status.exists()

    def job_ids(self) -> list[str]:
        return sorted(p.parent.name for p in self.root.glob("*/status.json"))

    def create_from_file(self, src: Path, filename: str | None = None) -> str:
        """Hash `src` and move/copy it into a new job (no-op if the job exists). Returns the id."""
        job_id = job_id_for(src)
        if self.exists(job_id):
            return job_id
        paths = self.paths(job_id)
        paths.root.mkdir(parents=True, exist_ok=True)
        suffix = Path(filename or src.name).suffix.lower() or ".bin"
        shutil.copyfile(src, paths.root / f"input{suffix}")
        write_json(paths.status, JobStatus(filename=filename or src.name).model_dump())
        return job_id

    def read(self, job_id: str) -> JobStatus:
        return JobStatus.model_validate(read_json(self.paths(job_id).status))

    def update(self, job_id: str, change: Callable[[JobStatus], None]) -> JobStatus:
        with self._lock:
            status = self.read(job_id)
            change(status)
            write_json(self.paths(job_id).status, status.model_dump())
            return status


class JobRunner:
    """Runs (job, instrument) tasks one at a time on a background thread."""

    def __init__(self, store: JobStore, engines: Engines) -> None:
        self._store = store
        self._engines = engines
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")
        self._pending: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    def submit(self, job_id: str, instrument: str) -> None:
        """Queue a part unless it is already done or queued."""
        key = (job_id, instrument)
        with self._lock:
            if key in self._pending:
                return
            part = self._store.read(job_id).parts.get(instrument)
            if part is not None and part.state == "done":
                return
            self._pending.add(key)

        def mark_queued(s: JobStatus) -> None:
            s.parts[instrument] = PartStatus()
            if s.shared.state == "failed":
                s.shared = SharedStatus()

        self._store.update(job_id, mark_queued)
        self._executor.submit(self._run, job_id, instrument)

    def resume_unfinished(self) -> None:
        """Re-queue parts left mid-flight by a previous server process."""
        for job_id in self._store.job_ids():
            for instrument, part in self._store.read(job_id).parts.items():
                if part.state not in TERMINAL:
                    self.submit(job_id, instrument)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run(self, job_id: str, instrument: str) -> None:
        paths = self._store.paths(job_id)
        try:
            run_shared(paths, self._engines, lambda stage: self._set_shared(job_id, stage))
            self._set_shared(job_id, "done", detected(paths))
            meta = run_part(
                paths, instrument, self._engines, lambda st: self._set_part(job_id, instrument, st)
            )
            self._set_part(job_id, instrument, "done", meta=asdict(meta))
        except PipelineError as exc:
            self._fail(job_id, instrument, exc.message)
        except Exception as exc:
            log.exception("pipeline crashed for %s/%s", job_id, instrument)
            self._fail(job_id, instrument, f"Unexpected error: {exc}")
        finally:
            with self._lock:
                self._pending.discard((job_id, instrument))

    def _set_shared(self, job_id: str, state: str, detected: dict[str, bool] | None = None) -> None:
        def change(s: JobStatus) -> None:
            s.shared = SharedStatus(state=state, detected=detected)  # type: ignore[arg-type]

        self._store.update(job_id, change)

    def _set_part(
        self, job_id: str, instrument: str, state: str, meta: dict[str, Any] | None = None
    ) -> None:
        def change(s: JobStatus) -> None:
            s.parts[instrument] = PartStatus(state=state, meta=meta)  # type: ignore[arg-type]

        self._store.update(job_id, change)

    def _fail(self, job_id: str, instrument: str, message: str) -> None:
        def change(s: JobStatus) -> None:
            if s.shared.state != "done":
                s.shared = SharedStatus(state="failed", error=message)
            s.parts[instrument] = PartStatus(state="failed", error=message)

        self._store.update(job_id, change)
