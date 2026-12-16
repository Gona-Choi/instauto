import json
import subprocess

import pytest
from PIL import Image

from app.tools.render import RenderError, ffmpeg_available, probe, render_plan

pytestmark = pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg 없음")


def _video(path, w, h, secs, audio):
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size={w}x{h}:rate=30:duration={secs}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}", "-shortest"]
    subprocess.run(cmd + ["-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def _streams(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.fixture
def media(tmp_path):
    files = {
        "portrait.mp4": _video(tmp_path / "portrait.mp4", 720, 1280, 3, audio=False),
        "landscape.mp4": _video(tmp_path / "landscape.mp4", 1280, 720, 3, audio=True),
    }
    img = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # 90도 회전된 사진
    Image.new("RGB", (1600, 900), (200, 120, 60)).save(img, exif=exif)
    files["photo.jpg"] = img
    return tmp_path, files


def test_render_plan_makes_vertical_mp4(media):
    tmp, files = media
    plan = {
        "style_preset": "style_04",
        "hook": {"text": "줄 서는 이유가\n따로 있었다", "duration": 2.0},
        "clips": [
            {"file": "portrait.mp4", "start": 0.5, "end": 2.0, "role": "main", "caption": "첫 일정은\n골목 카페"},
            {"file": "landscape.mp4", "start": 0.0, "end": 1.0, "role": "point", "caption": "무화과 라떼"},
            {"file": "photo.jpg", "duration": 1.2, "role": "main", "caption": "마무리"},
            {"file": "missing.mov", "start": 0, "end": 1, "role": "main", "caption": "없음"},
        ],
    }
    r = render_plan(plan, files, tmp / "out" / "reel.mp4")
    assert r["duration"] == pytest.approx(3.7, abs=0.05)
    assert any("missing.mov" in w for w in r["warnings"])

    info = _streams(r["video_path"])
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1080, 1920)
    assert any(s["codec_type"] == "audio" for s in info["streams"])
    assert float(info["format"]["duration"]) == pytest.approx(3.7, abs=0.15)


def test_range_past_end_is_clamped(media):
    tmp, files = media
    plan = {"style_preset": "style_05", "clips": [{"file": "portrait.mp4", "start": 2.0, "end": 9.0, "caption": ""}]}
    r = render_plan(plan, files, tmp / "clamp.mp4")
    assert r["duration"] == pytest.approx(1.0, abs=0.05)
    assert probe(tmp / "clamp.mp4")["height"] == 1920


def test_no_usable_clips_raises(tmp_path):
    with pytest.raises(RenderError):
        render_plan({"style_preset": "style_04", "clips": [{"file": "x.mov"}]}, {}, tmp_path / "x.mp4")
