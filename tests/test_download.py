"""The download script: patient with a busy server, strict about everything else."""

from __future__ import annotations

import importlib.util
import io
import urllib.error
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "ingestion" / "download.py"


@pytest.fixture
def download():
    spec = importlib.util.spec_from_file_location("download", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def server(answers: list[int | bytes], calls: list[str]):
    """A stand-in for urlopen that gives one answer per call: an HTTP error code or a body."""

    def urlopen(request, timeout):
        calls.append(request.full_url)
        answer = answers[len(calls) - 1]
        if isinstance(answer, int):
            raise urllib.error.HTTPError(request.full_url, answer, "error", {}, None)
        return io.BytesIO(answer)

    return urlopen


def test_a_busy_server_is_asked_again(download, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(download.urllib.request, "urlopen", server([503, 429, b"data"], calls))
    assert download.open_url("https://example.org/file", first_wait=0).read() == b"data"
    assert len(calls) == 3


def test_a_missing_file_fails_at_once(download, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(download.urllib.request, "urlopen", server([404, b"data"], calls))
    with pytest.raises(urllib.error.HTTPError):
        download.open_url("https://example.org/file", first_wait=0)
    assert len(calls) == 1


def test_a_file_with_the_wrong_content_is_refused(download, monkeypatch, tmp_path):
    monkeypatch.setattr(download, "RAW", tmp_path)
    monkeypatch.setattr(download.urllib.request, "urlopen", server([b"tampered"], []))
    with pytest.raises(ValueError, match="expected SHA-256"):
        download.fetch("file.csv", {"url": "https://example.org/file.csv", "sha256": "0" * 64})
    assert not list(tmp_path.glob("*"))
