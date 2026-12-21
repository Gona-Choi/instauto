"""API 서버. 실행: uvicorn app.main:app --reload  →  http://localhost:8000/docs"""
import re
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import brief as briefs
from . import formats, jobs, models, performance
from .config import MOCK_MODE, ROOT_DIR, STORAGE_DIR
from .profile import (list_series, load_character, load_profile, profile_exists, record_event, save_character,
                      save_profile, series_id)
from .tools import hooks
from .daily import get_daily, start_scheduler
from .topics import suggest_topics

app = FastAPI(title="인스타 콘텐츠 에이전트 서버", version="0.2.0")
start_scheduler()  # DAILY_NEWS_AT 이 있으면 매일 아침 AI 소식 TOP5를 만들어 둬요
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])

# 웹 화면 (빌드 없는 HTML). 온보딩: http://localhost:8000/web/onboarding/ → '서버에 저장'이 POST /profile 로 가요.
# 페이지가 ../../assets/fonts 로 폰트를 읽어서, 폰트 폴더도 같은 경로로 열어 둬요.
app.mount("/web", StaticFiles(directory=ROOT_DIR / "web", html=True), name="web")
app.mount("/assets/fonts", StaticFiles(directory=ROOT_DIR / "assets" / "fonts"), name="fonts")

MAX_FILES = 20
MAX_FILE_MB = 100
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm"}
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".webm"}
MAX_AUDIO_MB = 25


class ProfileIn(BaseModel):
    user_id: str = "demo"
    markdown: str = Field(..., description="온보딩에서 만든 style_profile.md 내용")
    series: str | None = Field(None, description="시리즈 이름 (예: 바이브코딩, 멜번 여행). 비면 기본 프로필")
    new: bool = Field(False, description="새 시리즈 만들기면 true. 같은 이름이 이미 있으면 409로 막아요")


class CharacterIn(BaseModel):
    user_id: str = "demo"
    markdown: str = Field(..., description="AI 릴스에 쓰는 내 캐릭터: 외모, 분위기, 자주 입는 스타일, 하지 않을 것")


class SourceIn(BaseModel):
    url: str
    title: str = ""
    published_at: str | None = None


class JobIn(BaseModel):
    user_id: str = "demo"
    format: str = Field(formats.DEFAULT_FORMAT, description="reel_footage(내 사진·영상 릴스) | reel_ai(AI 생성 릴스) | carousel(캐러셀)")
    upload_id: str | None = Field(None, description="reel_footage는 꼭 필요해요")
    topic: str = Field("", description="주제. carousel, reel_ai의 출발점 (GET /topics에서 고른 것 등)")
    description: str = Field("", description="상황 설명. reel_ai는 옷·브랜드 등 사실 정보도 여기에 (없는 건 지어내지 않아요)")
    sources: list[SourceIn] = Field(default_factory=list, description="carousel: 근거 자료 (GET /topics/news 결과의 sources를 그대로)")
    ai_images: bool = Field(False, description="carousel: 슬라이드 배경을 AI로 생성 (실제 모드에선 비용이 들어요)")
    series: str | None = Field(None, description="어떤 시리즈로 만들지 (GET /profile/{user_id}/series 목록의 series). 비면 기본 프로필")
    brief_id: str | None = Field(None, description="말로 한 브리프 (POST /briefs → 확인 POST /briefs/{id}/confirm). 확인한 것만 쓸 수 있어요")


class BriefConfirmIn(BaseModel):
    edits: dict = Field(default_factory=dict, description="고친 칸만: {\"mood\": \"밝게\", \"scenes\": [...]} (안 고쳤으면 비워 두기)")


class DecisionIn(BaseModel):
    """멈춘 단계(waiting.type)에 맞는 값만 보내면 돼요.
    pick_hook: hook_index, hook_text, caption_edits / pick_reference: reference_index, reference_url, reference_note
    check_draft: approve, feedback, caption_edits"""
    reference_index: int | None = None
    reference_url: str | None = None
    reference_note: str | None = None
    approve: bool = True
    feedback: str | None = None
    hook_index: int = 0
    hook_text: str | None = None                      # 후킹을 직접 고쳤으면
    caption_edits: dict[str, str] = Field(default_factory=dict)  # {"번호(0부터)": "고친 글"} 릴스: 컷 자막, 캐러셀: 슬라이드 본문


class ReelIn(BaseModel):
    user_id: str = "demo"
    posted_at: str = Field(..., description="게시 시각 ISO. 시간대가 없으면 한국 시간 (예: 2026-12-15T19:30)")
    job_id: str | None = Field(None, description="이 서버에서 만든 릴스면 job_id. 후킹 구조·프리셋을 자동으로 가져와요")
    link: str = ""
    title: str = ""
    format: str = Field("릴스", description="같은 형식끼리만 비교해요 (예: 릴스, 캐러셀)")
    hook_type: str | None = Field(None, description="job_id 없이 등록할 때 후킹 구조 17종 이름")
    style_preset: str | None = None
    series: str | None = Field(None, description="job_id 없이 등록할 때 어느 시리즈 릴스인지 (7일 성과가 그 시리즈 학습 기록에 쌓여요)")


class MetricsIn(BaseModel):
    user_id: str = "demo"
    checkpoint: str = Field(..., description="24h, 72h, 7d 중 하나")
    measured_at: str | None = Field(None, description="인사이트를 본 시각. 비우면 지금")
    views: int = Field(..., description="조회수 (Views)")
    viewers: int | None = Field(None, description="본 계정 수 (Viewers / 도달한 계정)")
    likes: int | None = None
    comments: int | None = None
    saves: int | None = None
    shares: int | None = None
    follows: int | None = None


class NoteIn(BaseModel):
    user_id: str = "demo"
    text: str


class TopicFeedbackIn(BaseModel):
    user_id: str = "demo"
    topic: str
    accepted: bool


@app.get("/health")
def health():
    return {"ok": True, "mock_mode": MOCK_MODE, "model_problems": models.problems()}


@app.get("/models")
def model_status():
    """에이전트별로 어느 회사·모델을 쓰는지, 키가 있는지 (키 값은 보여주지 않아요)."""
    return {"mock_mode": MOCK_MODE, "roles": models.status(), "problems": models.problems()}


@app.post("/briefs")
async def create_brief(user_id: str = Form("demo"), format: str = Form(""), text: str = Form(""),
                       audio: UploadFile | None = File(None), series: str = Form("")):
    """말로 하는 브리프. 녹음(audio)이나 받아 적은 글(text) 중 하나를 보내요.
    → 브리프 초안(status: draft) 또는 질문(status: needs_input). 확인은 POST /briefs/{id}/confirm"""
    if format and format not in formats.FORMATS:
        raise HTTPException(400, f"형식은 {', '.join(formats.FORMATS)} 중 하나예요")
    transcript = text.strip()
    if audio is not None and audio.filename:
        ext = Path(audio.filename).suffix.lower()
        if ext not in AUDIO_EXT:
            raise HTTPException(400, f"녹음 파일만 올릴 수 있어요 ({', '.join(sorted(AUDIO_EXT))})")
        data = await audio.read()
        if len(data) > MAX_AUDIO_MB * 1024 * 1024:
            raise HTTPException(400, f"녹음은 {MAX_AUDIO_MB}MB까지예요")
        folder = STORAGE_DIR / "briefs" / "audio"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{uuid.uuid4().hex[:12]}{ext}"
        path.write_bytes(data)
        transcript = (transcript + "\n" + briefs.transcribe(path)).strip()
    if not transcript:
        raise HTTPException(400, "녹음(audio)이나 글(text) 중 하나는 보내 주세요")
    return briefs.create(user_id, transcript, format, load_profile(user_id, series or None))


@app.get("/briefs/{brief_id}")
def get_brief(brief_id: str):
    record = briefs.load(brief_id)
    if not record:
        raise HTTPException(404, "브리프를 찾을 수 없어요")
    return record


@app.post("/briefs/{brief_id}/confirm")
def confirm_brief(brief_id: str, body: BriefConfirmIn):
    """사람이 브리프를 확인해요. 고친 칸이 있으면 edits 로 보내요."""
    record = briefs.confirm(brief_id, body.edits)
    if not record:
        raise HTTPException(404, "확인할 브리프가 없어요 (질문에 먼저 답해서 POST /briefs 를 다시 보내 주세요)")
    return record


@app.post("/profile")
def put_profile(body: ProfileIn):
    if body.new and not series_id(body.series):
        raise HTTPException(400, "새 시리즈 이름을 적어 주세요")
    if body.new and profile_exists(body.user_id, body.series):
        raise HTTPException(409, f"'{body.series}' 시리즈가 이미 있어요. 목록에서 골라 수정해 주세요")
    save_profile(body.user_id, body.markdown, body.series)
    return {"saved": True, "series": series_id(body.series)}


@app.get("/profile/{user_id}/series")
def get_series(user_id: str):
    """내 시리즈 목록. 비슷한 릴스는 여기서 골라 만들고, 새 내용이면 새 시리즈를 만들어요."""
    return {"user_id": user_id, "series": list_series(user_id)}


@app.get("/profile/{user_id}")
def get_profile(user_id: str, series: str | None = None):
    if series and not profile_exists(user_id, series):
        raise HTTPException(404, f"'{series}' 시리즈가 없어요")
    return {"user_id": user_id, "series": series_id(series), "markdown": load_profile(user_id, series)}


@app.post("/character")
def put_character(body: CharacterIn):
    save_character(body.user_id, body.markdown)
    return {"saved": True}


@app.get("/character/{user_id}")
def get_character(user_id: str):
    return {"user_id": user_id, "markdown": load_character(user_id)}


@app.get("/topics")
def topics(category: str = "일상 브이로그", k: int = 3):
    """주제 후보 k개 (1~5). 팀원마다 쓰는 개수가 달라요: members/*.md 참고"""
    return suggest_topics(category, k=max(1, min(k, 5)))


@app.get("/topics/news")
def news_topics(k: int = 5, refresh: bool = False):
    """전날 AI 소식 TOP k (기본 5). 하루 한 번 만들어 저장해 두고 다시 쓰고, refresh=true면 새로 모아요.
    각 주제의 sources 를 POST /jobs (format=carousel) 의 sources 로 넘기면 출처가 달린 카드뉴스가 돼요."""
    return get_daily(k=max(1, min(k, 10)), refresh=refresh)


@app.post("/topics/feedback")
def topic_feedback(body: TopicFeedbackIn):
    if not body.accepted:
        record_event(body.user_id, "topic_rejected", body.topic)
    return {"recorded": True}


@app.post("/uploads")
async def upload(files: list[UploadFile] = File(...)):
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"한 번에 최대 {MAX_FILES}개까지 올릴 수 있어요")
    upload_id = uuid.uuid4().hex[:12]
    folder = STORAGE_DIR / "uploads" / upload_id
    folder.mkdir(parents=True)
    saved = []
    for f in files:
        name = re.sub(r"[^\w.\-]", "_", Path(f.filename or "file").name)
        ext = Path(name).suffix.lower()
        kind = "image" if ext in IMAGE_EXT else "video" if ext in VIDEO_EXT else None
        if not kind:
            raise HTTPException(400, f"사진·영상만 올릴 수 있어요: {f.filename}")
        data = await f.read()
        if len(data) > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(400, f"파일 하나는 {MAX_FILE_MB}MB까지예요: {f.filename}")
        (folder / name).write_bytes(data)
        saved.append({"name": name, "kind": kind, "size": len(data)})
    return {"upload_id": upload_id, "files": saved}


def _files_of(upload_id: str) -> list[dict]:
    folder = STORAGE_DIR / "uploads" / re.sub(r"[^a-f0-9]", "", upload_id)
    if not folder.is_dir():
        raise HTTPException(404, "업로드를 찾을 수 없어요")
    out = []
    for p in sorted(folder.iterdir()):
        ext = p.suffix.lower()
        out.append({"name": p.name, "path": str(p), "kind": "image" if ext in IMAGE_EXT else "video"})
    return out


@app.get("/formats")
def list_formats():
    return {"default": formats.DEFAULT_FORMAT,
            "formats": [{"id": k, "label": v["label"], "needs_upload": v["needs_upload"], "output": v["output"]}
                        for k, v in formats.FORMATS.items()]}


@app.post("/jobs")
def create_job(body: JobIn):
    if body.format not in formats.FORMATS:
        raise HTTPException(400, f"형식은 {', '.join(formats.FORMATS)} 중 하나예요")
    files: list[dict] = []
    if body.upload_id:
        files = _files_of(body.upload_id)
    if formats.FORMATS[body.format]["needs_upload"] and not files:
        raise HTTPException(400, "사진·영상을 먼저 올려 주세요 (POST /uploads → upload_id)")
    if body.series and not profile_exists(body.user_id, body.series):
        raise HTTPException(404, f"'{body.series}' 시리즈가 없어요. 온보딩에서 먼저 만들어 주세요")
    brief = None
    if body.brief_id:
        record = briefs.load(body.brief_id)
        if not record:
            raise HTTPException(404, "브리프를 찾을 수 없어요")
        if not record.get("confirmed"):
            raise HTTPException(400, "브리프를 먼저 확인해 주세요 (POST /briefs/{id}/confirm)")
        brief = record["brief"]
    job_id = jobs.start_job(body.user_id, files, body.description, load_profile(body.user_id, body.series),
                            fmt=body.format, topic=body.topic or (brief or {}).get("topic") or "", brief=brief,
                            character_md=load_character(body.user_id) if body.format == "reel_ai" else "",
                            sources=[s.model_dump() for s in body.sources], ai_images=body.ai_images,
                            series=series_id(body.series))
    return {"job_id": job_id}


@app.get("/jobs/{job_id}")
def job_status(job_id: str):
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, "작업을 찾을 수 없어요")
    return job


@app.post("/jobs/{job_id}/decision")
def job_decision(job_id: str, body: DecisionIn):
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, "작업을 찾을 수 없어요")
    if job["status"] != "waiting_human":
        raise HTTPException(409, f"지금은 사람 확인 단계가 아니에요 (상태: {job['status']})")
    jobs.resume_job(job_id, body.model_dump())
    return {"resumed": True}


@app.get("/jobs/{job_id}/result")
def job_result(job_id: str):
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, "작업을 찾을 수 없어요")
    if job["status"] != "done":
        raise HTTPException(409, f"아직 끝나지 않았어요 (상태: {job['status']})")
    return {"plan": job["plan"], "result": job["result"]}


@app.get("/jobs/{job_id}/video")
def job_video(job_id: str):
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, "작업을 찾을 수 없어요")
    path = (job.get("result") or {}).get("video_path")
    if not path or not Path(path).exists():
        raise HTTPException(404, "만들어진 영상이 없어요 (RENDER_VIDEO 설정과 result.note를 확인하세요)")
    return FileResponse(path, media_type="video/mp4", filename=f"reel_{job_id}.mp4")


@app.get("/jobs/{job_id}/images/{index}")
def job_image(job_id: str, index: int):
    """캐러셀 슬라이드 이미지 (0부터, 0번이 표지)."""
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, "작업을 찾을 수 없어요")
    images = (job.get("result") or {}).get("images") or []
    if not 0 <= index < len(images) or not Path(images[index]).exists():
        raise HTTPException(404, "그 번호의 슬라이드가 없어요")
    return FileResponse(images[index], media_type="image/png", filename=f"{job_id}_{index + 1:02d}.png")


# ---------------- 성과 측정 (게시 후 24시간·72시간·7일, 손으로 입력) ----------------

def _perf(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except performance.PerformanceError as e:
        raise HTTPException(e.status, str(e))


@app.post("/performance/reels")
def register_reel(body: ReelIn):
    hook_type, preset, series = body.hook_type, body.style_preset, series_id(body.series)
    if body.job_id:
        job = jobs.get_job(body.job_id)
        if not job or job["status"] != "done":
            raise HTTPException(404, "완성된 작업을 찾을 수 없어요. 서버를 다시 켰다면 hook_type을 직접 적어 주세요")
        plan = job.get("plan") or {}
        hook_type = hook_type or (plan.get("hook") or {}).get("type")
        preset = preset or plan.get("style_preset")
        series = job.get("series", "")
        if "format" not in body.model_fields_set:   # 형식을 안 적었으면 작업의 형식으로 (릴스 / 캐러셀)
            body.format = formats.get(job.get("format"))["perf_format"]
    hook_type = hooks.normalize(hook_type) if hook_type else None
    return _perf(performance.register_reel, body.user_id, body.posted_at, link=body.link, fmt=body.format,
                 hook_type=hook_type, style_preset=preset, job_id=body.job_id, title=body.title, series=series)


@app.post("/performance/reels/{reel_id}/metrics")
def add_metrics(reel_id: str, body: MetricsIn):
    values = body.model_dump(exclude={"user_id", "checkpoint", "measured_at"})
    return _perf(performance.record_metrics, body.user_id, reel_id, body.checkpoint, values, body.measured_at)


@app.post("/performance/reels/{reel_id}/notes")
def add_note(reel_id: str, body: NoteIn):
    return _perf(performance.add_note, body.user_id, reel_id, body.text)


@app.get("/performance/{user_id}")
def performance_report(user_id: str):
    return performance.report(user_id)
