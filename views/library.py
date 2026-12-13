"""views/library.py — 3단계: 학년 선택 → 도서 목록 → 도서 상세(생각해볼 문제)"""
import streamlit as st

import catalog
import config
import db
import pii_guard
from views.state import go


def show_grades() -> None:
    st.title("📚 학년을 선택하세요")
    st.write(f"{st.session_state.user['nickname']} 님, 오늘은 어떤 책을 함께 생각해 볼까요?")

    grades = catalog.get_grades()

    # 학교급별 그룹핑 (초·중·고 확장 시 자동 분류)
    grouped: dict[str, list[dict]] = {}
    for grade in grades:
        level = catalog.infer_school_level(grade)
        grouped.setdefault(level, []).append(grade)

    level_order = [lv for lv in ("elementary", "middle", "high") if lv in grouped]
    for lv in level_order:
        st.subheader(config.SCHOOL_LEVEL_LABELS.get(lv, lv))
        cols = st.columns(2)
        for i, grade in enumerate(grouped[lv]):
            with cols[i % 2]:
                count = len(grade["books"])
                label = f"{grade['name']}\n\n도서 {count}권" if count else f"{grade['name']}\n\n(준비 중)"
                if st.button(label, key=f"grade_{grade['id']}", use_container_width=True, disabled=(count == 0)):
                    go("books", grade_id=grade["id"])
                    st.rerun()


def show_books() -> None:
    grade = catalog.get_grade(st.session_state.grade_id)
    if grade is None:
        go("grades")
        st.rerun()

    if st.button("← 학년 선택으로"):
        go("grades")
        st.rerun()

    st.title(f"📖 {grade['name']} 도서")
    st.caption("읽은 책을 선택하면 생각해볼 문제가 나옵니다.")

    for book in sorted(grade["books"], key=lambda b: b["session"]):
        with st.container(border=True):
            left, right = st.columns([4, 1])
            with left:
                st.markdown(f"**{book['session']}차시 · {book['theme']}**")
                st.markdown(f"### {book['title']}")
                info = " / ".join(x for x in [book.get("author", ""), book.get("publisher", "")] if x)
                if info:
                    st.caption(info)
            with right:
                st.write("")
                if st.button("선택", key=f"book_{book['id']}", use_container_width=True):
                    go("book", book_id=book["id"])
                    st.rerun()


def show_book_detail() -> None:
    book = catalog.get_book(st.session_state.grade_id, st.session_state.book_id)
    if book is None:
        go("books")
        st.rerun()

    if st.button("← 도서 목록으로"):
        go("books")
        st.rerun()

    st.caption(f"{book['session']}차시 · {book['theme']}")
    st.title(book["title"])
    info = " / ".join(x for x in [book.get("author", ""), book.get("publisher", "")] if x)
    if info:
        st.write(info)
    st.info(f"이번 책에서 기를 사고력: **{book['focus']}**")

    user_id = st.session_state.user["id"]
    answered = db.get_answered_question_ids(user_id, book["id"])
    chatted = db.get_chatted_question_ids(user_id, book["id"])
    reflected = db.get_reflected_question_ids(user_id, book["id"])

    # ---------- 손혜숙(2024) 반영: 학생 자기 질문 생성 (QAR 질문지 1·2) ----------
    with st.expander("❓ 내가 만든 질문 (읽으며 떠올린 질문지 1·2 — 나만의 질문으로 AI 대화하기)", expanded=False):
        st.caption(
            "책을 읽으며 스스로 만든 질문으로 소크라테스 탐구를 시작할 수 있어요. "
            "• **질문지 1 (어휘·내용 확인)**: 헷갈린 낱말·사건 메모  "
            "• **질문지 2 (나만의 쟁점 질문)**: 1차 생각 → AI 문답 → 성찰일지까지 직접 탐구"
        )
        with st.form(f"sq_form_{book['id']}", clear_on_submit=True):
            q_type = st.radio(
                "질문 유형",
                options=["inquiry", "fact"],
                horizontal=True,
                format_func=lambda k: "🔥 질문지 2: 생각해 볼 쟁점 질문 (AI 탐구 가능)" if k == "inquiry" else "📘 질문지 1: 어휘·내용 확인 메모",
            )
            sq_text = st.text_area(
                "내가 만든 질문",
                height=78,
                placeholder="예: 주인공이 끝까지 비밀을 지킨 선택은 정말 친구를 위한 것이었을까?",
            )
            sq_submit = st.form_submit_button("내 질문 등록하기 ➕", use_container_width=True)

        if sq_submit:
            cleaned_sq = sq_text.strip()
            found_pii = pii_guard.detect_pii(cleaned_sq)
            if found_pii:
                st.error(pii_guard.format_pii_warning(found_pii))
            elif len(cleaned_sq) < 6:
                st.warning("질문을 6자 이상으로 또렷하게 적어 주세요.")
            else:
                db.create_student_question(user_id, book["id"], q_type, cleaned_sq)
                st.success("내 질문이 등록되었습니다!")
                st.rerun()

        my_sqs = db.list_student_questions(user_id, book["id"])
        if my_sqs:
            st.markdown("##### 내가 등록한 질문 목록")
            for sq in my_sqs:
                sq_qid = f"sq-{sq['id']}"
                is_inq = sq["q_type"] == "inquiry"
                sq_done = sq_qid in answered
                sq_chat = sq_qid in chatted
                sq_ref = sq_qid in reflected
                with st.container(border=True):
                    tag = "🔥 질문지 2 (쟁점)" if is_inq else "📘 질문지 1 (어휘·사실)"
                    badges = (
                        ("  ✅ 1차" if sq_done else "")
                        + ("  💬 대화" if sq_chat else "")
                        + ("  📝 성찰" if sq_ref else "")
                    )
                    st.markdown(f"**{tag}**{badges}")
                    st.write(sq["question_text"])
                    if is_inq:
                        c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
                        with c1:
                            if st.button("내 생각 ✏️", key=f"sq_w_{sq['id']}", use_container_width=True):
                                go("question", question_id=sq_qid)
                                st.rerun()
                        with c2:
                            if st.button("AI 대화 🤖", key=f"sq_c_{sq['id']}", use_container_width=True, disabled=not sq_done):
                                go("chat", question_id=sq_qid)
                                st.rerun()
                        with c3:
                            if st.button("성찰일지 📝", key=f"sq_r_{sq['id']}", use_container_width=True, disabled=not sq_chat):
                                go("reflection", question_id=sq_qid)
                                st.rerun()
                        with c4:
                            if st.button("삭제", key=f"sq_d_{sq['id']}", use_container_width=True, disabled=sq_done):
                                db.delete_student_question(sq["id"], user_id)
                                st.rerun()
                    else:
                        if st.button("메모 삭제", key=f"sq_d_{sq['id']}"):
                            db.delete_student_question(sq["id"], user_id)
                            st.rerun()

    st.subheader("🤔 생각해볼 문제 (기본 4단계)")
    st.write("문제를 하나 골라 먼저 **내 생각**을 써 보세요. 그다음 소크라테스 AI와 대화합니다.")

    base_qids = {q["id"] for q in book["questions"]}
    total = len(book["questions"])
    st.progress(
        len(reflected & base_qids) / total if total else 0,
        text=(
            f"1차 작성 {len(answered & base_qids)}/{total}  ·  "
            f"AI 대화 {len(chatted & base_qids)}/{total}  ·  "
            f"성찰 완료 {len(reflected & base_qids)}/{total}"
        ),
    )

    for i, q in enumerate(book["questions"], start=1):
        with st.container(border=True):
            color = config.STAGE_COLOR.get(q["stage"], "gray")
            done = q["id"] in answered
            has_chat = q["id"] in chatted
            has_ref = q["id"] in reflected
            badges = (
                ("  ✅ 1차 작성" if done else "")
                + ("  💬 AI 대화" if has_chat else "")
                + ("  📝 성찰 완료" if has_ref else "")
            )
            st.markdown(f":{color}[**{i}. {q['stage']}**]{badges}")
            st.write(q["text"])
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if st.button(
                    "내 답 고치기 ✏️" if done else "내 생각 쓰기 ✏️",
                    key=f"q_{q['id']}",
                    use_container_width=True,
                ):
                    go("question", question_id=q["id"])
                    st.rerun()
            with col_b:
                if st.button(
                    "AI 대화 이어하기 🤖" if has_chat else "AI 대화하기 🤖",
                    key=f"chat_{q['id']}",
                    use_container_width=True,
                    disabled=not done,
                ):
                    go("chat", question_id=q["id"])
                    st.rerun()
            with col_c:
                if st.button(
                    "성찰일지 보기 📝" if has_ref else "성찰일지 쓰기 📝",
                    key=f"ref_{q['id']}",
                    use_container_width=True,
                    disabled=not has_chat,
                ):
                    go("reflection", question_id=q["id"])
                    st.rerun()
