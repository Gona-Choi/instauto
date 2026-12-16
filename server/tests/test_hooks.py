from app.profile import hook_types_from_profile
from app.tools import hooks
from app.tools.caption_rules import check_plan
from app.tools.rag import search_similar_posts


def _c(text, type_, why="이유"):
    return {"text": text, "type": type_, "why": why}


def test_seventeen_structures_and_legacy_names():
    assert len(hooks.names()) == 17 and len(set(hooks.names())) == 17
    assert hooks.normalize("반전형") == "부정·반전"
    assert hook_types_from_profile("- 선호: 감성형, 사건 먼저, 없는유형") == ["고백·서사", "사건 먼저"]
    assert hook_types_from_profile("- 선호: -") == ["완성컷·결과 먼저"]


def test_good_candidates_pass():
    cands = [_c("이 장면 보려고\n여기까지 왔다", "완성컷·결과 먼저"), _c("평일 아침인데\n줄이 이만큼", "사회적 증거")]
    assert hooks.check_candidates(cands, grounding="평일 아침 카페 앞 긴 줄") == []


def test_bad_candidates_are_caught():
    cands = [_c("멜버른 3일\n여기만 가면 돼요", "숫자·기간 약속"),   # 소재에 없는 숫자
             _c("OO에서\n꼭 먹을 것", "명령·문제 제기"),          # 빈칸
             _c("나만 이래?", "공감형"),                          # 17종에 없음
             _c("또 숫자", "숫자·기간 약속", why="")]             # 구조 겹침 + why 없음
    v = hooks.check_candidates(cands, grounding="멜버른 골목 카페")
    assert any("숫자 '3'" in x for x in v)
    assert any("빈칸" in x for x in v)
    assert any("'공감형'" in x for x in v)
    assert any("why" in x for x in v)
    assert any("겹쳐요" in x for x in v)


def test_check_plan_includes_hook_checks():
    plan = {"style_preset": "style_05", "clips": [{"role": "main", "caption": "골목 카페"}],
            "hook_candidates": [_c("기대 안 했는데\n최고였다", "반전형")]}
    assert any("17종에 없어요" in x for x in check_plan(plan))


def test_rag_returns_hook_structure_and_reads_legacy_names():
    hits = search_similar_posts("카페 디저트 바다 숙소", k=5)
    by_id = {h["id"]: h["hook_structure"] for h in hits}
    assert by_id == {"P001": "사회적 증거", "P002": "부정·반전"}  # P002는 예전 이름 '반전형'


def test_rag_prefers_users_hook_structure_on_tie():
    # 둘 다 한 단어씩 겹치면, 선호 구조(부정·반전)로 잘된 P002가 위로
    hits = search_similar_posts("디저트 숙소", prefer_hooks=["부정·반전"])
    assert [h["id"] for h in hits] == ["P002", "P001"]


def test_rag_marks_comment_bait():
    hits = {h["id"]: h["comment_bait"] for h in search_similar_posts("카페 디저트 바다 숙소")}
    assert hits == {"P001": True, "P002": False}
