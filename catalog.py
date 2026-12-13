"""catalog.py — 도서·문항 메타데이터(books.json + DB custom_books 병합) 로딩 및 조회

Streamlit 의존성 없이 FastAPI 백엔드와 Streamlit 양쪽에서 동일하게 동작하도록
표준 라이브러리 캐시(lru_cache + 30초 TTL 메모리 캐시)를 사용한다.
"""
import copy
import json
import time
from functools import lru_cache

import config
import db

STAGES_ORDER = ("해석", "근거·추론", "반론·평가", "나와 연결하기")

_CUSTOM_BOOKS_CACHE: tuple[float, list[dict]] | None = None
_CUSTOM_BOOKS_TTL_SEC = 30.0


def invalidate_custom_books_cache() -> None:
    """교사가 도서를 추가·수정·삭제했을 때 커스텀 도서 캐시를 즉시 비운다."""
    global _CUSTOM_BOOKS_CACHE
    _CUSTOM_BOOKS_CACHE = None


@lru_cache(maxsize=1)
def load_books() -> dict:
    """기본 books.json(60권)을 메모리에 캐시해 반환한다."""
    with open(config.BOOKS_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_base_book_ids() -> set[str]:
    """books.json 원본에 포함된 기본 도서 ID 집합."""
    return {b["id"] for g in load_books().get("grades", []) for b in g.get("books", [])}


def _safe_list_custom_books() -> list[dict]:
    global _CUSTOM_BOOKS_CACHE
    now = time.monotonic()
    if _CUSTOM_BOOKS_CACHE is not None and (now - _CUSTOM_BOOKS_CACHE[0]) < _CUSTOM_BOOKS_TTL_SEC:
        return copy.deepcopy(_CUSTOM_BOOKS_CACHE[1])
    try:
        rows = db.list_custom_books()
        _CUSTOM_BOOKS_CACHE = (now, rows)
        return copy.deepcopy(rows)
    except Exception:
        return []


def get_grades(include_inactive: bool = False) -> list[dict]:
    """books.json 기본 도서와 DB custom_books를 병합한 학년별 도서 목록을 반환한다."""
    base_data = copy.deepcopy(load_books())
    grades = base_data.get("grades", [])
    custom_rows = _safe_list_custom_books()
    custom_by_id = {row["book_id"]: row for row in custom_rows}

    grade_map = {g["id"]: g for g in grades}
    seen_ids: set[str] = set()

    # 1) 기본 60권에 DB 오버라이드(수정/숨김) 적용
    for g in grades:
        merged_books = []
        for b in g.get("books", []):
            bid = b["id"]
            seen_ids.add(bid)
            if bid in custom_by_id:
                ov = custom_by_id[bid]
                item = {
                    "id": bid,
                    "session": ov["session"],
                    "theme": ov["theme"],
                    "title": ov["title"],
                    "author": ov["author"],
                    "publisher": ov["publisher"],
                    "focus": ov["focus"],
                    "difficulty": ov["difficulty"],
                    "context_for_ai": ov["context_for_ai"],
                    "questions": ov["questions"],
                    "is_active": ov["is_active"],
                    "_source": "override",
                }
            else:
                item = dict(b)
                item["is_active"] = True
                item["_source"] = "base"
            if include_inactive or item["is_active"]:
                merged_books.append(item)
        g["books"] = merged_books

    # 2) 교사가 새로 추가한 커스텀 도서 병합
    for row in custom_rows:
        bid = row["book_id"]
        if bid in seen_ids:
            continue
        target_grade = grade_map.get(row["grade_id"])
        if target_grade is None:
            continue
        item = {
            "id": bid,
            "session": row["session"],
            "theme": row["theme"],
            "title": row["title"],
            "author": row["author"],
            "publisher": row["publisher"],
            "focus": row["focus"],
            "difficulty": row["difficulty"],
            "context_for_ai": row["context_for_ai"],
            "questions": row["questions"],
            "is_active": row["is_active"],
            "_source": "custom",
        }
        if include_inactive or item["is_active"]:
            target_grade["books"].append(item)

    # 3) 차시 순 정렬
    for g in grades:
        g["books"].sort(key=lambda x: (int(x.get("session", 999)), x["id"]))

    return grades


def get_grade(grade_id: str | None, include_inactive: bool = False) -> dict | None:
    if not grade_id:
        return None
    return next((g for g in get_grades(include_inactive=include_inactive) if g["id"] == grade_id), None)


def get_book(grade_id: str | None, book_id: str | None, include_inactive: bool = False) -> dict | None:
    grade = get_grade(grade_id, include_inactive=include_inactive)
    if grade is None or not book_id:
        return None
    return next((b for b in grade["books"] if b["id"] == book_id), None)


def _resolve_student_question(question_id: str) -> dict | None:
    """'sq-<id>' 형식의 학생 자기 질문을 일반 문항 dict 형식으로 변환한다."""
    if not question_id or not question_id.startswith("sq-"):
        return None
    try:
        sq_id = int(question_id.split("-", 1)[1])
    except ValueError:
        return None
    row = db.get_student_question(sq_id)
    if row is None:
        return None
    return {
        "id": question_id,
        "stage": "나만의 질문" if row["q_type"] == "inquiry" else "어휘·내용 질문",
        "text": row["question_text"],
        "is_student_question": True,
        "book_id": row["book_id"],
        "q_type": row["q_type"],
    }


def get_question(
    grade_id: str | None,
    book_id: str | None,
    question_id: str | None,
    include_inactive: bool = False,
) -> dict | None:
    book = get_book(grade_id, book_id, include_inactive=include_inactive)
    if book is None or not question_id:
        return None
    if question_id.startswith("sq-"):
        sq = _resolve_student_question(question_id)
        if sq and sq["book_id"] == book["id"]:
            return sq
        return None
    return next((q for q in book["questions"] if q["id"] == question_id), None)


def infer_school_level(grade: dict | None) -> str:
    """학년 객체에서 학교급('elementary'/'middle'/'high')을 판별한다."""
    if not grade:
        return "middle"
    if "school_level" in grade:
        return grade["school_level"]
    gid = grade.get("id", "")
    if gid.startswith("e"):
        return "elementary"
    if gid.startswith("h"):
        return "high"
    return "middle"


def get_min_answer_len(grade_id: str | None) -> int:
    level = infer_school_level(get_grade(grade_id, include_inactive=True))
    return config.MIN_ANSWER_LEN.get(level, config.DEFAULT_MIN_ANSWER_LEN)


def get_book_by_id(book_id: str | None) -> tuple[dict | None, dict | None]:
    """book_id만으로 (grade, book)을 찾는다 (숨김 도서 포함 — 대시보드·기록 조회용)."""
    if not book_id:
        return None, None
    for g in get_grades(include_inactive=True):
        for b in g["books"]:
            if b["id"] == book_id:
                return g, b
    return None, None


def get_question_by_id(question_id: str | None) -> tuple[dict | None, dict | None, dict | None]:
    """question_id만으로 (grade, book, question)을 찾는다 (숨김 도서 및 학생 자기 질문 포함)."""
    if not question_id:
        return None, None, None
    if question_id.startswith("sq-"):
        sq = _resolve_student_question(question_id)
        if sq:
            g, b = get_book_by_id(sq["book_id"])
            return g, b, sq
        return None, None, None
    for g in get_grades(include_inactive=True):
        for b in g["books"]:
            for q in b["questions"]:
                if q["id"] == question_id:
                    return g, b, q
    return None, None, None


def next_book_id_and_session(grade_id: str) -> tuple[str, int]:
    """해당 학년에 새로 추가할 도서의 다음 (book_id, session)을 자동 생성한다."""
    grade = get_grade(grade_id, include_inactive=True)
    books = grade["books"] if grade else []
    existing_ids = {b["id"] for b in books}
    next_session = max((int(b.get("session", 0)) for b in books), default=0) + 1
    num = next_session
    while f"{grade_id}-{num:02d}" in existing_ids:
        num += 1
    return f"{grade_id}-{num:02d}", next_session
