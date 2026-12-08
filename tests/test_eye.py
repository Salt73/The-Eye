"""Automated test suite for THE EYE (Online + Offline Read & Describe engine)."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw
import pytest

import eye_engine as ee


def _make_sample_image(path: Path) -> Path:
    im = Image.new("RGB", (320, 180), (45, 95, 205))  # Blue background
    draw = ImageDraw.Draw(im)
    draw.rectangle([20, 20, 150, 140], fill=(205, 45, 45))  # Red block
    im.save(path)
    return path


def test_color_and_brightness_analysis(tmp_path: Path) -> None:
    img_path = _make_sample_image(tmp_path / "colors.png")
    img = ee.load_image_safe(img_path)

    colors = ee.analyze_dominant_colors(img, top_k=5)
    names = [name for name, _ in colors]
    assert "Blue" in names
    assert "Red" in names

    w, h, lighting = ee.analyze_brightness_and_size(img)
    assert (w, h) == (320, 180)
    assert isinstance(lighting, str) and len(lighting) > 0


def test_list_images_filters_extensions(tmp_path: Path) -> None:
    _make_sample_image(tmp_path / "a.png")
    _make_sample_image(tmp_path / "b.jpg")
    (tmp_path / "notes.txt").write_text("ignore me", encoding="utf-8")

    found = ee.list_images_in_folder(tmp_path)
    assert [p.name for p in found] == ["a.png", "b.jpg"]


def test_api_key_save_and_load(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    env_file = tmp_path / ".env"

    assert ee.get_api_key(env_file) == ""
    ee.save_api_key("AIzaSyTestKeyValue12345", env_file)
    assert ee.get_api_key(env_file) == "AIzaSyTestKeyValue12345"


def test_online_mode_requires_api_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    img_path = _make_sample_image(tmp_path / "no_key.png")
    engine = ee.TheEyeEngine(env_path=tmp_path / ".env")

    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        engine.analyze(img_path, task="read", engine="online")


def test_online_read_and_describe_paths(tmp_path: Path) -> None:
    img_path = _make_sample_image(tmp_path / "online.png")
    env_file = tmp_path / ".env"
    ee.save_api_key("AIzaSyFakeKeyForUnitTest99", env_file)
    engine = ee.TheEyeEngine(env_path=env_file)

    with patch.object(engine, "_run_online_gemini", return_value=("مرحبا World 2026!", "Online (Gemini Vision: gemini-3.8-flash)")):
        res_read = engine.analyze(img_path, task="read", engine="online", language="Auto (Arabic + English)")
        assert "مرحبا" in res_read.text
        assert "Online" in res_read.engine_used

    with patch.object(
        engine,
        "_run_online_gemini",
        return_value=("1. Scene Overview\nBlue canvas with 1 red square.", "Online (Gemini Vision: gemini-3.8-flash)"),
    ):
        res_desc = engine.analyze(img_path, task="describe", engine="online", language="English")
        assert "Scene Overview" in res_desc.text


def test_auto_mode_falls_back_to_offline_when_disconnected(tmp_path: Path) -> None:
    img_path = _make_sample_image(tmp_path / "fallback.png")
    env_file = tmp_path / ".env"
    ee.save_api_key("AIzaSyFakeKeyForUnitTest99", env_file)
    engine = ee.TheEyeEngine(env_path=env_file)

    with patch("eye_engine.has_internet", return_value=False):
        with patch.object(engine, "_run_offline_read", return_value=("OFFLINE 123", "Offline (EasyOCR: ar+en)", [])):
            res = engine.analyze(img_path, task="read", engine="auto")
            assert res.text == "OFFLINE 123"
            assert "Offline" in res.engine_used
            assert any("No internet" in w for w in res.warnings)


def test_offline_describe_and_exports(tmp_path: Path) -> None:
    img_path = _make_sample_image(tmp_path / "offline_desc.png")
    engine = ee.TheEyeEngine(env_path=tmp_path / ".env")

    with patch.object(engine, "_ensure_offline_vision_models", side_effect=RuntimeError("mock uncached")):
        res = engine.analyze(img_path, task="describe", engine="offline")

    assert "1. Scene Overview" in res.text
    assert "2. Objects & Exact Counts" in res.text
    assert "3. Colors & Visual Details" in res.text
    assert "4. Visible Text / Symbols" in res.text
    assert "Blue" in res.text and "Red" in res.text

    txt_path = ee.export_results_txt([res], tmp_path / "report.txt")
    csv_path = ee.export_results_csv([res], tmp_path / "report.csv")
    assert txt_path.exists() and "offline_desc.png" in txt_path.read_text(encoding="utf-8")
    assert csv_path.exists() and csv_path.read_bytes().startswith(b"\xef\xbb\xbf")
