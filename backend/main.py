"""backend/main.py — 필로로그 AI v2.0 FastAPI 초고속 REST + SSE 백엔드

기존 핵심 파이썬 모듈(config, db, catalog, prompts, llm_client, pii_guard, diagnostic_data)을
그대로 재사용하며, Next.js(React) 프런트엔드와 연동한다.
실행(philologue/ 루트에서):
    python -m uvicorn backend.main:app --reload --port 8000
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import catalog
import config
import db
import diagnostic_data
import llm_client
import pii_guard
import prompts

app = FastAPI(title="Philologue AI API", version="2.0.0")

# CORS 설정: 로컬 개발(localhost:3000) 및 Vercel 배포 도메인 허용
_allowed_origins = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]
_allow_origin_regex = os.getenv("CORS_ORIGIN_REGEX", r"https://.*\.vercel\.app")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 간단한 메모리 로그인 실패 횟수 제한 (5회 연속 실패 시 30초 제한)
_LOGIN_FAILS: dict[str, list[float]] = defaultdict(list)
_MAX_LOGIN_FAILS = 5
_LOCKOUT_SECONDS = 30


@app.on_event("startup")
def _on_startup() -> None:
    db.init_db()


# ---------- 공통 인증 의존성 ----------
def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")
    user = db.get_user_by_session(token)
    if user is None:
        raise HTTPException(status_code=401, detail="세션이 만료되었거나 유효하지 않습니다. 다시 로그인해 주세요.")
    return user


def require_teacher(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "teacher":
        raise HTTPException(status_code=403, detail="교사·연구자 권한이 필요합니다.")
    return user


def _build_session_payload(user: dict) -> dict[str, Any]:
    ctrl = db.get_research_control_settings()
    is_student = user.get("role") != "teacher"
    today_calls = db.count_today_ai_calls(user["id"]) if is_student else 0
    needs_diag = (
        user.get("role") == "student"
        and bool(user.get("pledge_agreed"))
        and not bool(user.get("diagnostic_done"))
        and not db.has_any_answer(user["id"])
    )
    providers = {}
    for k, label in config.LLM_PROVIDERS.items():
        avail, msg = llm_client.get_provider_status(k)
        providers[k] = {"label": label, "available": avail, "status": msg}
    return {
        "user": user,
        "needs_diagnostic": needs_diag,
        "research_control": ctrl,
        "today_ai_calls": today_calls,
        "daily_ai_quota": config.DAILY_AI_QUOTA,
        "reading_levels": config.READING_LEVELS,
        "max_turns_by_level": config.MAX_TURNS_BY_LEVEL,
        "ai_error_types": config.AI_ERROR_TYPES,
        "community_response_types": config.COMMUNITY_RESPONSE_TYPES,
        "change_type_labels": config.CHANGE_TYPE_LABELS,
        "default_provider": config.DEFAULT_LLM_PROVIDER,
        "providers": providers,
        "db_status": db.get_db_status_label(),
        "session_idle_minutes": config.SESSION_IDLE_MINUTES,
    }


def _resolve_book_and_question(question_id: str, book_id: str | None = None) -> tuple[dict, dict, dict]:
    g, b, q = catalog.get_question_by_id(question_id)
    if g is None or b is None or q is None:
        raise HTTPException(status_code=404, detail="해당 도서 또는 문항을 찾을 수 없습니다.")
    if book_id and b["id"] != book_id:
        raise HTTPException(status_code=400, detail="문항과 도서 정보가 일치하지 않습니다.")
    return g, b, q


def _to_csv_bytes(rows: list[dict], fieldnames: list[str]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")


# ---------- Pydantic 요청 모델 ----------
class LoginReq(BaseModel):
    username: str
    password: str
    remember_refresh: bool = True


class SignupReq(BaseModel):
    username: str
    nickname: str
    password: str
    teacher_code: str = ""


class LevelUpdateReq(BaseModel):
    reading_level: str


class DiagnosticSubmitReq(BaseModel):
    phase: str = "pre"
    school_level: str = "middle"
    selected_indices: list[int]


class StudentQuestionReq(BaseModel):
    book_id: str
    q_type: str = "inquiry"
    question_text: str


class AnswerReq(BaseModel):
    book_id: str
    question_id: str
    evidence_quote: str
    answer: str


class ChatStreamReq(BaseModel):
    message: str = ""
    preferred_provider: str | None = None


class CritiqueReq(BaseModel):
    error_type: str
    error_note: str = ""


class ReflectionReq(BaseModel):
    book_id: str
    question_id: str
    changed_mind: str
    content: str
    discussion_question: str


class CommunityCommentReq(BaseModel):
    response_type: str = "agree"
    content: str


class ResearchControlReq(BaseModel):
    research_lock_mode: bool
    locked_provider: str
    adaptive_turn_cap: bool
    prompt_version: str = Field(default=config.PROMPT_VERSION)


class CmsQuestionItem(BaseModel):
    id: str = ""
    stage: str
    text: str


class CmsBookReq(BaseModel):
    book_id: str = ""
    grade_id: str
    session: int
    theme: str
    title: str
    author: str = ""
    publisher: str = ""
    focus: str = ""
    difficulty: str = "standard"
    context_for_ai: str = ""
    is_active: bool = True
    questions: list[CmsQuestionItem]


class CmsDraftReq(BaseModel):
    grade_name: str
    title: str
    author: str = ""
    theme: str = ""
    focus: str = ""
    context_for_ai: str = ""
    preferred_provider: str | None = None


# ---------- 1. Health & Keep-Alive ----------
@app.get("/api/health")
def health_check() -> dict[str, Any]:
    db_ok = db.ping_db()
    return {
        "ok": db_ok,
        "service": "philologue-ai-api",
        "version": "2.0.0",
        "db_backend": db.get_db_backend(),
        "schema_version": db._SCHEMA_VERSION,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }


# ---------- 2. Auth & User ----------
@app.post("/api/auth/login")
def login(req: LoginReq) -> dict[str, Any]:
    key = req.username.strip().lower() or "_empty"
    now = time.time()
    recent_fails = [t for t in _LOGIN_FAILS[key] if now - t < _LOCKOUT_SECONDS]
    _LOGIN_FAILS[key] = recent_fails
    if len(recent_fails) >= _MAX_LOGIN_FAILS:
        remain = int(_LOCKOUT_SECONDS - (now - recent_fails[0]))
        raise HTTPException(
            status_code=429,
            detail=f"비밀번호 입력 오류가 반복되어 {max(1, remain)}초간 로그인을 잠시 제한합니다.",
        )

    user = db.verify_user(req.username, req.password)
    if user is None:
        _LOGIN_FAILS[key].append(now)
        fails = len(_LOGIN_FAILS[key])
        if fails >= _MAX_LOGIN_FAILS:
            raise HTTPException(
                status_code=429,
                detail=f"로그인에 {_MAX_LOGIN_FAILS}회 연속 실패하여 {_LOCKOUT_SECONDS}초간 입력을 제한합니다.",
            )
        raise HTTPException(
            status_code=401,
            detail=f"아이디 또는 비밀번호가 올바르지 않습니다. (실패 {fails}/{_MAX_LOGIN_FAILS}회)",
        )

    _LOGIN_FAILS.pop(key, None)
    ttl = config.SESSION_TTL_HOURS if req.remember_refresh else 2
    token = db.create_session(user["id"], ttl_hours=ttl)
    payload = _build_session_payload(user)
    payload["token"] = token
    payload["remember_refresh"] = req.remember_refresh
    return payload


@app.post("/api/auth/signup")
def signup(req: SignupReq) -> dict[str, Any]:
    code = req.teacher_code.strip()
    if code and code != config.TEACHER_ACCESS_CODE:
        raise HTTPException(status_code=400, detail="교사 초대 코드가 올바르지 않습니다.")
    role = "teacher" if code == config.TEACHER_ACCESS_CODE else "student"
    ok, msg = db.create_user(req.username, req.nickname, req.password, role=role)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    if role == "teacher":
        u = db.verify_user(req.username, req.password)
        if u:
            db.set_pledge_agreed(u["id"])
        msg = "교사·연구자 회원가입이 완료되었습니다. 로그인해 주세요."
    return {"ok": True, "message": msg, "role": role}


@app.post("/api/auth/logout")
def logout(user: dict = Depends(get_current_user)) -> dict[str, bool]:
    db.delete_all_user_sessions(user["id"])
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: dict = Depends(get_current_user)) -> dict[str, Any]:
    return _build_session_payload(user)


@app.post("/api/auth/pledge")
def agree_pledge(user: dict = Depends(get_current_user)) -> dict[str, Any]:
    db.set_pledge_agreed(user["id"])
    user["pledge_agreed"] = True
    return _build_session_payload(user)


@app.put("/api/auth/reading-level")
def update_my_level(req: LevelUpdateReq, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    ctrl = db.get_research_control_settings()
    if user.get("role") != "teacher" and ctrl["research_lock_mode"]:
        raise HTTPException(status_code=403, detail="수업·연구 통제 모드에서는 독해 수준을 직접 변경할 수 없습니다.")
    if req.reading_level not in config.READING_LEVELS:
        raise HTTPException(status_code=400, detail="지원하지 않는 독해 수준입니다.")
    db.update_reading_level(user["id"], req.reading_level)
    user["reading_level"] = req.reading_level
    return _build_session_payload(user)


# ---------- 3. 사전/사후 QAR 독해 수준 진단 ----------
@app.get("/api/diagnostic")
def get_diagnostic(user: dict = Depends(get_current_user)) -> dict[str, Any]:
    history = db.get_user_diagnostics(user["id"])
    public_sets = {}
    for lv, item in diagnostic_data.DIAGNOSTIC_SETS.items():
        public_sets[lv] = {
            "label": item["label"],
            "title": item["title"],
            "passage": item["passage"],
            "questions": [
                {"qar": q["qar"], "text": q["text"], "options": q["options"]}
                for q in item["questions"]
            ],
        }
    return {"sets": public_sets, "history": history}


@app.post("/api/diagnostic/submit")
def submit_diagnostic(req: DiagnosticSubmitReq, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    if req.school_level not in diagnostic_data.DIAGNOSTIC_SETS:
        raise HTTPException(status_code=400, detail="올바르지 않은 학교급입니다.")
    if req.phase not in ("pre", "post"):
        raise HTTPException(status_code=400, detail="진단 구분은 pre 또는 post여야 합니다.")
    dset = diagnostic_data.DIAGNOSTIC_SETS[req.school_level]
    qs = dset["questions"]
    if len(req.selected_indices) != len(qs):
        raise HTTPException(status_code=400, detail="4개 문항에 모두 답해 주세요.")

    score = 0
    details = []
    for idx, (q, chosen) in enumerate(zip(qs, req.selected_indices)):
        is_correct = int(chosen) == int(q["answer_idx"])
        if is_correct:
            score += 1
        details.append(
            {
                "q_no": idx + 1,
                "qar": q["qar"],
                "selected": int(chosen),
                "correct_idx": q["answer_idx"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )
    assigned = diagnostic_data.score_to_level(score)
    rec_id = db.save_diagnostic_result(
        user_id=user["id"],
        phase=req.phase,
        school_level=req.school_level,
        score=score,
        max_score=len(qs),
        assigned_level=assigned,
        answers_detail=details,
    )
    return {
        "record_id": rec_id,
        "score": score,
        "max_score": len(qs),
        "assigned_level": assigned,
        "assigned_label": config.READING_LEVELS[assigned],
        "details": details,
        "history": db.get_user_diagnostics(user["id"]),
    }


@app.post("/api/diagnostic/skip")
def skip_diagnostic(user: dict = Depends(get_current_user)) -> dict[str, bool]:
    db.mark_diagnostic_skipped(user["id"])
    return {"ok": True}


# ---------- 4. 도서 카탈로그 & 학생 QAR 자기 질문 ----------
@app.get("/api/catalog/grades")
def list_grades(user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grades = catalog.get_grades(include_inactive=False)
    for g in grades:
        g["school_level"] = catalog.infer_school_level(g)
        g["school_level_label"] = config.SCHOOL_LEVEL_LABELS.get(g["school_level"], g["school_level"])
    return {"grades": grades}


@app.get("/api/catalog/books/{book_id}")
def get_book_detail(book_id: str, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grade, book = catalog.get_book_by_id(book_id)
    if grade is None or book is None:
        raise HTTPException(status_code=404, detail="도서를 찾을 수 없습니다.")
    uid = user["id"]
    answered = sorted(db.get_answered_question_ids(uid, book_id))
    chatted = sorted(db.get_chatted_question_ids(uid, book_id))
    reflected = sorted(db.get_reflected_question_ids(uid, book_id))
    sqs = db.list_student_questions(uid, book_id)
    return {
        "grade": {"id": grade["id"], "name": grade["name"], "school_level": catalog.infer_school_level(grade)},
        "book": book,
        "min_answer_len": catalog.get_min_answer_len(grade["id"]),
        "answered_ids": answered,
        "chatted_ids": chatted,
        "reflected_ids": reflected,
        "student_questions": sqs,
    }


@app.post("/api/student-questions")
def create_sq(req: StudentQuestionReq, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    cleaned = req.question_text.strip()
    found_pii = pii_guard.detect_pii(cleaned)
    if found_pii:
        raise HTTPException(status_code=400, detail=pii_guard.format_pii_warning(found_pii))
    if len(cleaned) < 6:
        raise HTTPException(status_code=400, detail="질문을 6자 이상으로 또렷하게 적어 주세요.")
    sq_id = db.create_student_question(user["id"], req.book_id, req.q_type, cleaned)
    return {"id": sq_id, "question_id": f"sq-{sq_id}", "items": db.list_student_questions(user["id"], req.book_id)}


@app.delete("/api/student-questions/{sq_id}")
def delete_sq(sq_id: int, user: dict = Depends(get_current_user)) -> dict[str, bool]:
    db.delete_student_question(sq_id, user["id"])
    return {"ok": True}


# ---------- 5. 1차 해석 + 원문 근거 + 원본 기준선 잠금 ----------
@app.get("/api/answers/{question_id}")
def get_answer_state(question_id: str, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grade, book, q = _resolve_book_and_question(question_id)
    uid = user["id"]
    baseline = db.get_baseline_answer(uid, question_id)
    latest = db.get_latest_answer(uid, question_id)
    has_chat = bool(db.get_chat_logs(uid, question_id))
    if has_chat and baseline is None and latest is not None:
        baseline = db.lock_baseline_answer(uid, question_id)
    return {
        "grade": {"id": grade["id"], "name": grade["name"]},
        "book": book,
        "question": q,
        "min_answer_len": catalog.get_min_answer_len(grade["id"]),
        "baseline": baseline,
        "latest": latest,
        "is_locked": baseline is not None or has_chat,
    }


@app.post("/api/answers")
def save_answer_api(req: AnswerReq, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grade, book, q = _resolve_book_and_question(req.question_id, req.book_id)
    uid = user["id"]
    if db.get_baseline_answer(uid, req.question_id) is not None or db.get_chat_logs(uid, req.question_id):
        raise HTTPException(
            status_code=409,
            detail="AI 대화가 시작되어 1차 해석 원본이 잠겨 있습니다. 바뀐 생각은 성찰일지에 작성해 주세요.",
        )

    cleaned_ev = req.evidence_quote.strip()
    cleaned_ans = req.answer.strip()
    found_pii = pii_guard.detect_pii(f"{cleaned_ev}\n{cleaned_ans}")
    if found_pii:
        raise HTTPException(status_code=400, detail=pii_guard.format_pii_warning(found_pii))
    if len(cleaned_ev) < 10:
        raise HTTPException(status_code=400, detail=f"책의 근거 장면·문장을 10자 이상 적어 주세요. (현재 {len(cleaned_ev)}자)")
    min_len = catalog.get_min_answer_len(grade["id"])
    if len(cleaned_ans) < min_len:
        raise HTTPException(status_code=400, detail=f"내 생각을 최소 {min_len}자 이상 써 주세요. (현재 {len(cleaned_ans)}자)")

    rec_id = db.save_answer(uid, book["id"], q["id"], cleaned_ans, evidence_quote=cleaned_ev)
    return {"id": rec_id, "latest": db.get_latest_answer(uid, q["id"])}


# ---------- 6. 소크라테스 AI 대화 (실시간 SSE 스트리밍 + 메타 독자 비평) ----------
@app.get("/api/chat/{question_id}")
def get_chat_state(question_id: str, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grade, book, q = _resolve_book_and_question(question_id)
    uid = user["id"]
    latest = db.get_latest_answer(uid, question_id)
    if latest is None:
        raise HTTPException(status_code=400, detail="AI와 대화하기 전에 먼저 원문 근거와 1차 생각을 저장해 주세요.")
    baseline = db.lock_baseline_answer(uid, question_id) or latest
    logs = db.get_chat_logs(uid, question_id)
    user_turns = sum(1 for row in logs if row["role"] == "user")
    ctrl = db.get_research_control_settings()
    level = user.get("reading_level", "standard")
    max_turns = config.MAX_TURNS_BY_LEVEL.get(level, config.MAX_CHAT_TURNS) if ctrl["adaptive_turn_cap"] else config.MAX_CHAT_TURNS
    is_student = user.get("role") != "teacher"
    today_calls = db.count_today_ai_calls(uid) if is_student else 0

    preview_prompt = prompts.build_system_prompt(
        book=book,
        question=q,
        first_answer=baseline["answer"],
        reading_level=level,
        turn_no=user_turns,
        max_turns=max_turns,
        evidence_quote=baseline.get("evidence_quote", ""),
    )
    return {
        "grade": {"id": grade["id"], "name": grade["name"]},
        "book": book,
        "question": q,
        "baseline": baseline,
        "logs": logs,
        "user_turns": user_turns,
        "max_turns": max_turns,
        "today_ai_calls": today_calls,
        "daily_ai_quota": config.DAILY_AI_QUOTA,
        "research_control": ctrl,
        "prompt_preview": preview_prompt,
    }


@app.post("/api/chat/{question_id}/stream")
def stream_chat_api(question_id: str, req: ChatStreamReq, user: dict = Depends(get_current_user)):
    _, book, q = _resolve_book_and_question(question_id)
    uid = user["id"]
    latest = db.get_latest_answer(uid, question_id)
    if latest is None:
        raise HTTPException(status_code=400, detail="먼저 1차 생각을 저장해 주세요.")
    baseline = db.lock_baseline_answer(uid, question_id) or latest
    first_answer = baseline["answer"]
    evidence_quote = baseline.get("evidence_quote", "")

    logs = db.get_chat_logs(uid, question_id)
    user_turns = sum(1 for row in logs if row["role"] == "user")
    ctrl = db.get_research_control_settings()
    level = user.get("reading_level", "standard")
    max_turns = config.MAX_TURNS_BY_LEVEL.get(level, config.MAX_CHAT_TURNS) if ctrl["adaptive_turn_cap"] else config.MAX_CHAT_TURNS
    is_student = user.get("role") != "teacher"
    preferred = ctrl["locked_provider"] if (is_student and ctrl["research_lock_mode"]) else req.preferred_provider
    active_provider, active_model, notice = llm_client.resolve_provider(preferred)

    if is_student and config.DAILY_AI_QUOTA > 0 and active_provider != "demo":
        today_calls = db.count_today_ai_calls(uid)
        if today_calls >= config.DAILY_AI_QUOTA:
            raise HTTPException(
                status_code=429,
                detail=f"오늘의 AI 대화 한도({config.DAILY_AI_QUOTA}회)를 모두 사용했어요. 데모 모드로 연습하거나 성찰일지를 작성해 보세요.",
            )

    cleaned_msg = req.message.strip()
    is_opening = len(logs) == 0 and cleaned_msg == ""

    if not is_opening:
        if not cleaned_msg:
            raise HTTPException(status_code=400, detail="메시지를 입력해 주세요.")
        if user_turns >= max_turns:
            raise HTTPException(status_code=400, detail=f"이 문항의 대화({max_turns}턴)를 모두 마쳤습니다. 성찰일지로 이동해 주세요.")
        found_pii = pii_guard.detect_pii(cleaned_msg)
        if found_pii:
            raise HTTPException(status_code=400, detail=pii_guard.format_pii_warning(found_pii))

    next_turn = 0 if is_opening else user_turns + 1
    sys_prompt = prompts.build_system_prompt(
        book=book,
        question=q,
        first_answer=first_answer,
        reading_level=level,
        turn_no=next_turn,
        max_turns=max_turns,
        evidence_quote=evidence_quote,
    )
    api_messages = [{"role": "user", "content": prompts.build_opening_user_trigger(first_answer)}]
    for row in logs:
        api_messages.append({"role": row["role"], "content": row["content"]})
    if not is_opening:
        api_messages.append({"role": "user", "content": cleaned_msg})

    prompt_version = ctrl["prompt_version"]

    def event_generator():
        chunks: list[str] = []
        try:
            stream_iter, stream_meta, _ = llm_client.stream_socratic_reply(
                system_prompt=sys_prompt,
                messages=api_messages,
                preferred_provider=preferred,
                book=book,
                question=q,
                first_answer=first_answer,
                reading_level=level,
                turn_no=next_turn,
                max_turns=max_turns,
            )
            if notice:
                yield f"data: {json.dumps({'type': 'notice', 'message': notice}, ensure_ascii=False)}\n\n"
            for piece in stream_iter:
                chunks.append(piece)
                yield f"data: {json.dumps({'type': 'chunk', 'text': piece}, ensure_ascii=False)}\n\n"
            reply = "".join(chunks).strip()
            if not reply:
                raise RuntimeError("AI가 빈 응답을 반환했습니다.")
            used_model = stream_meta.get("model", active_model)
            user_log_id = None
            if not is_opening:
                user_log_id = db.save_chat_message(
                    user_id=uid,
                    book_id=book["id"],
                    question_id=q["id"],
                    role="user",
                    content=cleaned_msg,
                    turn_no=next_turn,
                    reading_level=level,
                    model_name="",
                    prompt_version=prompt_version,
                )
            ai_log_id = db.save_chat_message(
                user_id=uid,
                book_id=book["id"],
                question_id=q["id"],
                role="assistant",
                content=reply,
                turn_no=next_turn,
                reading_level=level,
                model_name=used_model,
                prompt_version=prompt_version,
            )
            done_payload = {
                "type": "done",
                "user_log_id": user_log_id,
                "assistant_log_id": ai_log_id,
                "model": used_model,
                "user_turns": next_turn,
                "today_ai_calls": db.count_today_ai_calls(uid) if is_student else 0,
            }
            yield f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/chat/{log_id}/critique")
def save_critique_api(log_id: int, req: CritiqueReq, user: dict = Depends(get_current_user)) -> dict[str, bool]:
    if req.error_type not in config.AI_ERROR_TYPES:
        raise HTTPException(status_code=400, detail="올바르지 않은 비평 유형입니다.")
    found_pii = pii_guard.detect_pii(req.error_note)
    if found_pii:
        raise HTTPException(status_code=400, detail=pii_guard.format_pii_warning(found_pii))
    ok = db.save_error_critique(log_id, user["id"], req.error_type, req.error_note)
    if not ok:
        raise HTTPException(status_code=404, detail="해당 AI 응답 로그를 찾을 수 없습니다.")
    return {"ok": True}


@app.delete("/api/chat/{log_id}/critique")
def clear_critique_api(log_id: int, user: dict = Depends(get_current_user)) -> dict[str, bool]:
    db.clear_error_critique(log_id, user["id"])
    return {"ok": True}


# ---------- 7. 독립 성찰일지 ----------
@app.get("/api/reflections/{question_id}")
def get_reflection_state(question_id: str, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grade, book, q = _resolve_book_and_question(question_id)
    uid = user["id"]
    baseline = db.get_baseline_answer(uid, question_id) or db.get_latest_answer(uid, question_id)
    if baseline is None:
        raise HTTPException(status_code=400, detail="먼저 1차 생각을 저장해 주세요.")
    logs = db.get_chat_logs(uid, question_id)
    latest_ref = db.get_latest_reflection(uid, question_id)
    base_qids = {x["id"] for x in book["questions"]}
    reflected_base = db.get_reflected_question_ids(uid, book["id"]) & base_qids
    return {
        "grade": {"id": grade["id"], "name": grade["name"]},
        "book": book,
        "question": q,
        "baseline": baseline,
        "logs": logs,
        "user_turns": sum(1 for r in logs if r["role"] == "user"),
        "latest_reflection": latest_ref,
        "min_answer_len": catalog.get_min_answer_len(grade["id"]),
        "all_base_completed": len(reflected_base) >= len(book["questions"]),
    }


@app.post("/api/reflections")
def save_reflection_api(req: ReflectionReq, user: dict = Depends(get_current_user)) -> dict[str, Any]:
    grade, book, q = _resolve_book_and_question(req.question_id, req.book_id)
    cleaned_final = req.content.strip()
    cleaned_dq = req.discussion_question.strip()
    found_pii = pii_guard.detect_pii(f"{cleaned_final}\n{cleaned_dq}")
    if found_pii:
        raise HTTPException(status_code=400, detail=pii_guard.format_pii_warning(found_pii))
    min_len = catalog.get_min_answer_len(grade["id"])
    if len(cleaned_final) < min_len:
        raise HTTPException(status_code=400, detail=f"최종 판단과 이유를 최소 {min_len}자 이상 적어 주세요. (현재 {len(cleaned_final)}자)")
    if len(cleaned_dq) < 8:
        raise HTTPException(status_code=400, detail="친구들과 나눌 토론 질문을 8자 이상으로 한 문장 적어 주세요.")
    rec_id = db.save_reflection(
        user_id=user["id"],
        book_id=book["id"],
        question_id=q["id"],
        content=cleaned_final,
        changed_mind=req.changed_mind,
        discussion_question=cleaned_dq,
    )
    base_qids = {x["id"] for x in book["questions"]}
    reflected_base = db.get_reflected_question_ids(user["id"], book["id"]) & base_qids
    return {
        "id": rec_id,
        "latest_reflection": db.get_latest_reflection(user["id"], q["id"]),
        "all_base_completed": len(reflected_base) >= len(book["questions"]),
    }


# ---------- 8. 학급 탐구공동체 토론 보드 ----------
@app.get("/api/community")
def get_community(book_id: str | None = Query(default=None), user: dict = Depends(get_current_user)) -> dict[str, Any]:
    items = db.list_community_board_items(book_id=book_id, viewer_user_id=user["id"])
    all_items = items if book_id is None else db.list_community_board_items(book_id=None, viewer_user_id=user["id"])
    book_options = []
    seen_bids: set[str] = set()
    for it in all_items:
        bid = it["book_id"]
        if bid not in seen_bids:
            seen_bids.add(bid)
            g, b = catalog.get_book_by_id(bid)
            book_options.append({"book_id": bid, "label": f"[{g['name']}] {b['title']}" if (g and b) else bid})
    book_options.sort(key=lambda x: x["book_id"])

    label_map = {x["book_id"]: x["label"] for x in book_options}
    for it in items:
        it["book_label"] = label_map.get(it["book_id"], it["book_id"])
        it["is_mine"] = it["user_id"] == user["id"]
    return {"items": items, "top3": items[:3], "books": book_options}


@app.post("/api/community/{reflection_id}/vote")
def vote_community(reflection_id: int, user: dict = Depends(get_current_user)) -> dict[str, bool]:
    voted = db.toggle_community_vote(reflection_id, user["id"])
    return {"voted": voted}


@app.post("/api/community/{reflection_id}/comments")
def comment_community(
    reflection_id: int, req: CommunityCommentReq, user: dict = Depends(get_current_user)
) -> dict[str, Any]:
    cleaned = req.content.strip()
    found_pii = pii_guard.detect_pii(cleaned)
    if found_pii:
        raise HTTPException(status_code=400, detail=pii_guard.format_pii_warning(found_pii))
    if len(cleaned) < 5:
        raise HTTPException(status_code=400, detail="의견을 5자 이상으로 또렷하게 적어 주세요.")
    cid = db.add_community_comment(reflection_id, user["id"], req.response_type, cleaned)
    return {"id": cid}


# ---------- 9. 교사·연구자 대시보드 ----------
@app.get("/api/teacher/overview")
def teacher_overview(_: dict = Depends(require_teacher)) -> dict[str, Any]:
    students = db.list_students_with_stats()
    diag_map = db.get_latest_diagnostic_summary_by_user()
    for s in students:
        s["diagnostic"] = diag_map.get(s["id"])
    return {
        "students": students,
        "kpis": {
            "student_count": len(students),
            "total_answers": sum(s["answered_q"] for s in students),
            "total_turns": sum(s["user_turns"] for s in students),
            "total_reflections": sum(s["reflected_q"] for s in students),
            "total_flagged": sum(s["flagged_cnt"] for s in students),
        },
        "research_control": db.get_research_control_settings(),
    }


@app.put("/api/teacher/students/{student_id}/level")
def teacher_update_level(student_id: int, req: LevelUpdateReq, _: dict = Depends(require_teacher)) -> dict[str, bool]:
    if req.reading_level not in config.READING_LEVELS:
        raise HTTPException(status_code=400, detail="올바르지 않은 독해 수준입니다.")
    db.update_reading_level(student_id, req.reading_level)
    return {"ok": True}


@app.put("/api/teacher/research-control")
def teacher_update_control(req: ResearchControlReq, _: dict = Depends(require_teacher)) -> dict[str, Any]:
    if req.locked_provider not in config.LLM_PROVIDERS:
        raise HTTPException(status_code=400, detail="올바르지 않은 AI 엔진입니다.")
    db.set_app_setting("research_lock_mode", "1" if req.research_lock_mode else "0")
    db.set_app_setting("locked_provider", req.locked_provider)
    db.set_app_setting("adaptive_turn_cap", "1" if req.adaptive_turn_cap else "0")
    db.set_app_setting("prompt_version", req.prompt_version.strip() or config.PROMPT_VERSION)
    return {"research_control": db.get_research_control_settings()}


@app.get("/api/teacher/students/{student_id}/questions")
def teacher_student_questions(student_id: int, _: dict = Depends(require_teacher)) -> dict[str, Any]:
    items = db.get_student_questions_summary(student_id)
    for it in items:
        _, book, q = catalog.get_question_by_id(it["question_id"])
        it["label"] = f"{book['title']} · ({q['stage']}) {q['text']}" if (book and q) else it["question_id"]
    return {"questions": items}


@app.get("/api/teacher/students/{student_id}/questions/{question_id}")
def teacher_student_detail(student_id: int, question_id: str, _: dict = Depends(require_teacher)) -> dict[str, Any]:
    return {
        "answers": db.get_answer_history(student_id, question_id),
        "chats": db.get_chat_logs(student_id, question_id),
        "reflections": db.get_reflection_history(student_id, question_id),
    }


@app.get("/api/teacher/comparison")
def teacher_comparison(_: dict = Depends(require_teacher)) -> dict[str, Any]:
    records = db.get_comparison_records()
    for r in records:
        g, b, q = catalog.get_question_by_id(r["question_id"])
        r["grade_name"] = g["name"] if g else ""
        r["book_title"] = b["title"] if b else r["book_id"]
        r["stage"] = q["stage"] if q else "기타"
        r["question_text"] = q["text"] if q else r["question_id"]
    return {"records": records}


@app.get("/api/teacher/audit")
def teacher_audit(_: dict = Depends(require_teacher)) -> dict[str, Any]:
    flagged = db.get_flagged_chat_logs()
    discussions = db.get_latest_discussion_questions()
    type_counts: dict[str, int] = {}
    for item in flagged:
        et = item.get("error_type") or "hallucination"
        label = config.AI_ERROR_TYPES.get(et, "기타/미분류")
        item["error_type_label"] = label
        type_counts[label] = type_counts.get(label, 0) + 1
        _, b, q = catalog.get_question_by_id(item["question_id"])
        item["question_label"] = f"{b['title']} · ({q['stage']}) {q['text']}" if (b and q) else item["question_id"]
    for d_item in discussions:
        g, b = catalog.get_book_by_id(d_item["book_id"])
        d_item["book_label"] = f"[{g['name']}] {b['title']}" if (g and b) else d_item["book_id"]
    return {"flagged": flagged, "type_counts": type_counts, "discussions": discussions}


@app.get("/api/teacher/cms/books")
def teacher_cms_books(_: dict = Depends(require_teacher)) -> dict[str, Any]:
    return {"grades": catalog.get_grades(include_inactive=True), "stages_order": list(catalog.STAGES_ORDER)}


@app.post("/api/teacher/cms/books")
def teacher_cms_upsert(req: CmsBookReq, user: dict = Depends(require_teacher)) -> dict[str, Any]:
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="도서명을 입력해 주세요.")
    if len(req.questions) != 4 or any(not q.text.strip() for q in req.questions):
        raise HTTPException(status_code=400, detail="4단계 소크라테스 문항 4개를 모두 입력해 주세요.")

    bid = req.book_id.strip()
    base_ids = catalog.get_base_book_ids()
    if not bid:
        bid, auto_session = catalog.next_book_id_and_session(req.grade_id)
        session_num = req.session or auto_session
        is_override = False
    else:
        session_num = req.session
        is_override = bid in base_ids

    qs = [
        {
            "id": q.id.strip() or f"{bid}-q{i}",
            "stage": q.stage.strip() or catalog.STAGES_ORDER[i - 1],
            "text": q.text.strip(),
        }
        for i, q in enumerate(req.questions, start=1)
    ]
    db.upsert_custom_book(
        book_id=bid,
        grade_id=req.grade_id,
        session=session_num,
        theme=req.theme or "자유 주제",
        title=req.title,
        author=req.author,
        publisher=req.publisher,
        focus=req.focus or "비판적 사고",
        difficulty=req.difficulty,
        context_for_ai=req.context_for_ai,
        questions=qs,
        is_active=req.is_active,
        is_override=is_override,
        created_by=user["id"],
    )
    catalog.invalidate_custom_books_cache()
    return {"ok": True, "book_id": bid}


@app.delete("/api/teacher/cms/books/{book_id}")
def teacher_cms_delete(book_id: str, _: dict = Depends(require_teacher)) -> dict[str, bool]:
    db.delete_custom_book(book_id)
    catalog.invalidate_custom_books_cache()
    return {"ok": True}


@app.post("/api/teacher/cms/draft-questions")
def teacher_cms_draft(req: CmsDraftReq, _: dict = Depends(require_teacher)) -> dict[str, Any]:
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="도서명을 먼저 입력해 주세요.")
    drafts, used = llm_client.generate_book_question_drafts(
        grade_name=req.grade_name,
        title=req.title,
        author=req.author,
        theme=req.theme,
        focus=req.focus,
        context_for_ai=req.context_for_ai,
        preferred_provider=req.preferred_provider,
    )
    return {"drafts": drafts, "model": used}


@app.get("/api/teacher/export/{dataset_name}")
def teacher_export_csv(
    dataset_name: str,
    mask_pii: bool = Query(default=True),
    _: dict = Depends(require_teacher),
) -> Response:
    datasets = db.export_anonymized_datasets(mask_pii=mask_pii)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    spec_map = {
        "answers": (
            f"philologue_answers_{stamp}.csv",
            datasets["answers"],
            ["record_id", "anon_id", "reading_level", "book_id", "question_id", "is_baseline", "char_len", "evidence_quote", "answer", "created_at"],
        ),
        "chat_logs": (
            f"philologue_chat_logs_{stamp}.csv",
            datasets["chat_logs"],
            ["log_id", "anon_id", "book_id", "question_id", "turn_no", "role", "reading_level", "model_name", "prompt_version", "flagged_error", "error_type", "error_note", "content", "created_at"],
        ),
        "reflections": (
            f"philologue_reflections_{stamp}.csv",
            datasets["reflections"],
            ["record_id", "anon_id", "reading_level", "book_id", "question_id", "changed_mind", "char_len", "final_judgment", "discussion_question", "created_at"],
        ),
        "coding_pairs": (
            f"philologue_coding_sheet_QE_{stamp}.csv",
            datasets["coding_pairs"],
            ["anon_id", "book_id", "question_id", "pair_no", "reading_level", "model_name", "flagged_error", "ai_question", "student_response", "ai_code_Q1_Q5_QX_QR", "student_code_E0_E3", "coder_memo"],
        ),
        "diagnostics": (
            f"philologue_diagnostics_{stamp}.csv",
            db.export_anonymized_diagnostics(),
            ["record_id", "anon_id", "phase", "school_level", "score", "max_score", "assigned_level", "created_at"],
        ),
        "student_questions": (
            f"philologue_student_questions_{stamp}.csv",
            db.export_anonymized_student_questions(mask_pii=mask_pii),
            ["record_id", "anon_id", "book_id", "question_id", "q_type", "question_text", "created_at"],
        ),
        "community_comments": (
            f"philologue_community_comments_{stamp}.csv",
            db.export_anonymized_community_activity(mask_pii=mask_pii),
            ["comment_id", "reflection_id", "book_id", "question_id", "anon_id", "response_type", "content", "created_at"],
        ),
    }
    if dataset_name not in spec_map:
        raise HTTPException(status_code=404, detail="지원하지 않는 데이터셋입니다.")
    fname, rows, cols = spec_map[dataset_name]
    data = _to_csv_bytes(rows, cols)
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
