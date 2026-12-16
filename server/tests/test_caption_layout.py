from app.tools.caption_layout import CANVAS, MIN_FONT_PX, layout_caption, layout_for_preset

BOXED = {"font": "Pretendard", "weight": "Bold", "size": 12, "color": "#000000", "stroke": None,
         "background": {"color": "#00CFC6", "opacity": 1.0, "radius": 0, "height": 14, "width": 14}, "shadow": None}
STROKED = {"font": "서울한강체", "weight": "B", "size": 30.3, "color": "#00CFC6",
           "stroke": {"color": "#000000", "width": 11}, "background": None, "shadow": None}


def _inside(lay):
    b, s = lay["bounds"], lay["safe_area"]
    return b["x"] >= s["x"] and b["y"] >= s["y"] and b["x"] + b["w"] <= s["x"] + s["w"] and b["y"] + b["h"] <= s["y"] + s["h"]


def test_one_box_from_longest_line():
    lay = layout_caption("짧은 줄\n이 줄이 훨씬 더 길어요", BOXED, "main")
    assert lay["box"] is not None
    longest = max(ln["w"] for ln in lay["lines"])
    assert lay["box"]["w"] > longest  # 패딩 포함, 가장 긴 줄 기준
    assert all(ln["x"] >= lay["box"]["x"] for ln in lay["lines"])  # 두 줄 모두 박스 하나 안에
    assert lay["box"]["h"] > sum(ln["h"] for ln in lay["lines"]) * 0.9


def test_lines_share_one_size_and_scale_together():
    a = layout_caption("첫 줄\n둘째 줄", STROKED, "intro")
    b = layout_caption("첫 줄\n둘째 줄", STROKED, "intro", size_scale=0.5)
    assert len({ln["h"] for ln in a["lines"]}) == 1
    assert b["font_px"] == round(a["font_px"] * 0.5) or abs(b["font_px"] - a["font_px"] * 0.5) <= 1
    assert b["lines"][0]["h"] < a["lines"][0]["h"]


def test_overflow_shrinks_proportionally_into_safe_area():
    lay = layout_caption("이 문장은 너무 길어서 화면 밖으로\n나가 버리는 아주 긴 두 번째 줄", STROKED, "intro")
    assert lay["fits"] and lay["scale_applied"] < 1
    assert _inside(lay)
    assert any("줄였어요" in w for w in lay["warnings"])
    assert lay["stroke_px"] == round(lay["font_px"] * 11 / 100)  # 테두리도 같이 줄어듦


def test_cannot_fit_reports_min_size():
    lay = layout_caption("가" * 80, STROKED, "intro")
    assert not lay["fits"] and lay["font_px"] == MIN_FONT_PX


def test_missing_font_falls_back_with_warning():
    style = {**BOXED, "font": "Orbit", "weight": "Regular"}
    lay = layout_caption("포인트", style, "point")
    assert lay["font_path"].endswith("Pretendard-Bold.woff2")
    assert any("Orbit" in w for w in lay["warnings"])


def test_every_preset_role_lays_out_inside_safe_area():
    from app.tools.presets import preset_ids
    for pid in preset_ids():
        for role in ("intro", "main", "point"):
            lay = layout_for_preset("줄 서는 이유가\n따로 있었다", pid, role)
            assert lay and lay["fits"] and _inside(lay), (pid, role)
            assert lay["bounds"]["x"] + lay["bounds"]["w"] <= CANVAS[0]
