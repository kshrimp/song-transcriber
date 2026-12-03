"""HTTP routes. No pipeline logic lives here."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.instruments import INSTRUMENTS
from app.jobs import JobRunner, JobStatus, JobStore, job_id_for
from app.paths import JobPaths
from app.pipeline.errors import PipelineError
from app.pipeline.ingest import probe_duration
from app.settings import Settings

router = APIRouter(prefix="/api")

JOB_ID_PATTERN = r"^[0-9a-f]{16}$"
CHUNK = 1 << 20


def get_store(request: Request) -> JobStore:
    return request.app.state.store


def get_runner(request: Request) -> JobRunner:
    return request.app.state.runner


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


Store = Annotated[JobStore, Depends(get_store)]
Runner = Annotated[JobRunner, Depends(get_runner)]
Config = Annotated[Settings, Depends(get_settings)]


class JobCreated(BaseModel):
    job_id: str


class PartRequest(BaseModel):
    instrument: str


class InstrumentInfo(BaseModel):
    id: str
    label: str
    transposable: bool


@router.get("/instruments")
def list_instruments() -> list[InstrumentInfo]:
    return [
        InstrumentInfo(id=k, label=v.label, transposable=v.transposable)
        for k, v in INSTRUMENTS.items()
    ]


@router.post("/jobs", status_code=201)
async def create_job(
    response: Response,
    store: Store,
    runner: Runner,
    settings: Config,
    file: Annotated[UploadFile, File()],
    instrument: Annotated[str, Form()],
) -> JobCreated:
    _check_instrument(instrument)
    max_bytes = settings.max_upload_mb * CHUNK
    with tempfile.TemporaryDirectory(dir=store.root) as tmp_dir:
        tmp = Path(tmp_dir) / f"upload{Path(file.filename or '').suffix.lower()}"
        size = 0
        with tmp.open("wb") as out:
            while chunk := await file.read(CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(413, f"file is larger than {settings.max_upload_mb} MB")
                out.write(chunk)
        try:
            duration = probe_duration(tmp)
        except PipelineError as exc:
            raise HTTPException(415, exc.message) from exc
        if duration > settings.max_duration_s:
            minutes = settings.max_duration_s / 60
            raise HTTPException(422, f"recording is longer than {minutes:g} minutes")

        job_id = job_id_for(tmp)
        existed = store.exists(job_id)
        store.create_from_file(tmp, filename=file.filename or tmp.name)

    runner.submit(job_id, instrument)
    if existed:
        response.status_code = 200
    return JobCreated(job_id=job_id)


@router.post("/jobs/{job_id}/parts", status_code=202)
def add_part(job_id: str, body: PartRequest, store: Store, runner: Runner) -> JobStatus:
    _check_job(store, job_id)
    _check_instrument(body.instrument)
    runner.submit(job_id, body.instrument)
    return store.read(job_id)


@router.get("/jobs/{job_id}")
def get_job(job_id: str, store: Store) -> JobStatus:
    _check_job(store, job_id)
    return store.read(job_id)


@router.get("/jobs/{job_id}/{name}")
def get_job_file(
    job_id: str, name: Literal["audio.wav", "beats.json"], store: Store
) -> FileResponse:
    paths = _check_job(store, job_id)
    return _file(paths.audio if name == "audio.wav" else paths.beats)


@router.get("/jobs/{job_id}/parts/{instrument}/{name}")
def get_part_file(
    job_id: str,
    instrument: str,
    name: Literal["source.wav", "score.musicxml", "score.mid"],
    store: Store,
) -> FileResponse:
    paths = _check_job(store, job_id)
    _check_instrument(instrument)
    path = {
        "source.wav": paths.source,
        "score.musicxml": paths.musicxml,
        "score.mid": paths.midi,
    }[name](instrument)
    return _file(path)


def _check_job(store: JobStore, job_id: str) -> JobPaths:
    if not re.fullmatch(JOB_ID_PATTERN, job_id) or not store.exists(job_id):
        raise HTTPException(404, "unknown job")
    return store.paths(job_id)


def _check_instrument(instrument: str) -> None:
    if instrument not in INSTRUMENTS:
        raise HTTPException(422, f"unknown instrument {instrument!r}")


def _file(path: Path) -> FileResponse:
    if not path.exists():
        raise HTTPException(404, "not ready")
    media = {
        ".wav": "audio/wav",
        ".json": "application/json",
        ".mid": "audio/midi",
        ".musicxml": "application/vnd.recordare.musicxml+xml",
    }
    return FileResponse(path, media_type=media.get(path.suffix, "application/octet-stream"))
