from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings
from tests.fakes import FakeBeatTracker, FakeSeparator, FakeTranscriber, fake_engines


class Harness:
    def __init__(
        self, client: TestClient, sep: FakeSeparator, beats: FakeBeatTracker, tr: FakeTranscriber
    ) -> None:
        self.client, self.separator, self.beats, self.transcriber = client, sep, beats, tr

    def upload(self, path: Path, instrument: str = "piano"):
        with path.open("rb") as f:
            return self.client.post(
                "/api/jobs", files={"file": (path.name, f)}, data={"instrument": instrument}
            )

    def wait(self, job_id: str, instrument: str, timeout: float = 30.0) -> dict:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.client.get(f"/api/jobs/{job_id}").json()
            part = status["parts"].get(instrument)
            if part and part["state"] in ("done", "failed"):
                return status
            time.sleep(0.05)
        raise AssertionError(f"timed out waiting for {instrument}")


@pytest.fixture
def harness(tmp_path: Path) -> Iterator[Harness]:
    engines, sep, beats, tr = fake_engines()
    settings = Settings(data_dir=tmp_path / "jobs", max_duration_s=60)
    with TestClient(create_app(settings, engines)) as client:
        yield Harness(client, sep, beats, tr)


def test_upload_produces_score_and_audio(harness: Harness, tone_wav: Path):
    res = harness.upload(tone_wav, "piano")
    assert res.status_code == 201
    job_id = res.json()["job_id"]

    status = harness.wait(job_id, "piano")
    assert status["shared"]["state"] == "done"
    part = status["parts"]["piano"]
    assert part["state"] == "done", part["error"]
    assert part["meta"]["bpm"] == 120
    assert part["meta"]["beats_per_bar"] == 4
    assert part["meta"]["feel"] == "swing"

    base = f"/api/jobs/{job_id}"
    xml = harness.client.get(f"{base}/parts/piano/score.musicxml")
    assert xml.status_code == 200 and b"<score-partwise" in xml.content
    assert harness.client.get(f"{base}/parts/piano/score.mid").status_code == 200
    assert harness.client.get(f"{base}/parts/piano/source.wav").status_code == 200
    assert harness.client.get(f"{base}/audio.wav").status_code == 200
    beats = harness.client.get(f"{base}/beats.json").json()
    assert beats["beat_times"][0] == pytest.approx(0.25)


@pytest.mark.parametrize("instrument", ["bass", "horns", "other"])
def test_every_instrument_notates(harness: Harness, tone_wav: Path, instrument: str):
    job_id = harness.upload(tone_wav, instrument).json()["job_id"]
    part = harness.wait(job_id, instrument)["parts"][instrument]
    assert part["state"] == "done", part["error"]


def test_switching_instrument_reuses_shared_stages(harness: Harness, tone_wav: Path):
    job_id = harness.upload(tone_wav, "piano").json()["job_id"]
    harness.wait(job_id, "piano")

    res = harness.client.post(f"/api/jobs/{job_id}/parts", json={"instrument": "horns"})
    assert res.status_code == 202
    assert harness.wait(job_id, "horns")["parts"]["horns"]["state"] == "done"

    assert (harness.separator.calls, harness.beats.calls, harness.transcriber.calls) == (1, 1, 2)


def test_reupload_returns_existing_job_without_rework(harness: Harness, tone_wav: Path):
    first = harness.upload(tone_wav).json()["job_id"]
    harness.wait(first, "piano")
    again = harness.upload(tone_wav)
    assert again.status_code == 200
    assert again.json()["job_id"] == first
    harness.wait(first, "piano")
    assert harness.transcriber.calls == 1


def test_rejects_unknown_instrument(harness: Harness, tone_wav: Path):
    assert harness.upload(tone_wav, "kazoo").status_code == 422


def test_rejects_non_audio(harness: Harness, tmp_path: Path):
    text = tmp_path / "notes.txt"
    text.write_text("not audio")
    res = harness.upload(text)
    assert res.status_code == 415
    assert "audio" in res.json()["detail"]


def test_rejects_too_long(tmp_path: Path, tone_wav: Path):
    engines, *_ = fake_engines()
    settings = Settings(data_dir=tmp_path / "jobs", max_duration_s=10)
    with TestClient(create_app(settings, engines)) as client, tone_wav.open("rb") as f:
        res = client.post("/api/jobs", files={"file": ("t.wav", f)}, data={"instrument": "piano"})
    assert res.status_code == 422


def test_rejects_too_large(tmp_path: Path, tone_wav: Path):
    engines, *_ = fake_engines()
    settings = Settings(data_dir=tmp_path / "jobs", max_upload_mb=0)
    with TestClient(create_app(settings, engines)) as client, tone_wav.open("rb") as f:
        res = client.post("/api/jobs", files={"file": ("t.wav", f)}, data={"instrument": "piano"})
    assert res.status_code == 413


def test_unknown_or_malformed_job_is_404(harness: Harness):
    assert harness.client.get("/api/jobs/0123456789abcdef").status_code == 404
    assert harness.client.get("/api/jobs/..%2F..%2Fetc").status_code == 404


def test_absent_instrument_is_refused_not_transcribed(tmp_path: Path, tone_wav: Path):
    # Solo piano: every stem except piano holds only faint bleed.
    silent = frozenset({"drums", "bass", "other", "vocals", "guitar"})
    engines, separator, beats, transcriber = fake_engines(silent)
    settings = Settings(data_dir=tmp_path / "jobs", max_duration_s=60)
    with TestClient(create_app(settings, engines)) as client:
        h = Harness(client, separator, beats, transcriber)
        job_id = h.upload(tone_wav, "horns").json()["job_id"]
        status = h.wait(job_id, "horns")

    assert status["shared"]["detected"] == {
        "piano": True,
        "bass": False,
        "horns": False,
        "other": False,
    }
    horns = status["parts"]["horns"]
    assert horns["state"] == "failed"
    assert horns["error"] == "No horns found in this recording. Found: Piano."
    assert transcriber.calls == 0
