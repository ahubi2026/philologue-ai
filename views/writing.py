"""views/writing.py — 4단계: 문항별 내 생각 쓰기(1차 해석·원문 근거 저장 및 원본 잠금)"""
import streamlit as st

import catalog
import db
import pii_guard
from views.state import go


def show_question() -> None:
    book = catalog.get_book(st.session_state.grade_id, st.session_state.book_id)
    q = catalog.get_question(st.session_state.grade_id, st.session_state.book_id, st.session_state.question_id)
    if book is None or q is None:
        go("book")
        st.rerun()

    user_id = st.session_state.user["id"]
    min_len = catalog.get_min_answer_len(st.session_state.grade_id)

    if st.button("← 생각해볼 문제로"):
        go("book")
        st.rerun()

    st.caption(f"{book['title']} · {q['stage']}")
    st.subheader(q["text"])

    baseline = db.get_baseline_answer(user_id, q["id"])
    latest = db.get_latest_answer(user_id, q["id"])
    has_started_chat = bool(db.get_chat_logs(user_id, q["id"]))
    if has_started_chat and baseline is None and latest is not None:
        baseline = db.lock_baseline_answer(user_id, q["id"])

    is_locked = baseline is not None or has_started_chat

    st.markdown("#### ✏️ 내 생각 쓰기 (1차 해석 · 원문 근거)")
    if is_locked:
        st.info(
            "🔒 **1차 해석 원본이 잠겨 있습니다.** "
            "소크라테스 AI와 대화를 시작한 뒤에는 처음 생각(사전 기준선)을 보존하기 위해 수정할 수 없습니다. "
            "생각이 달라진 내용은 **성찰일지(최종 판단)**에 기록해 주세요."
        )
        shown = baseline or latest
        if shown:
            with st.container(border=True):
                if shown.get("evidence_quote"):
                    st.markdown("**📖 내가 찾은 책 속 근거 (장면·쪽수·문장)**")
                    st.write(shown["evidence_quote"])
                    st.divider()
                st.markdown("**✏️ 나의 1차 해석 (원본)**")
                st.write(shown["answer"])
                st.caption(f"원본 저장 시각: {shown['created_at'].replace('T', ' ')}")
    else:
        st.write(
            "AI와 대화하기 전에 **먼저 책을 읽고 내 생각과 원문 근거**를 써 보세요. "
            "AI와 대화를 시작하면 처음 생각은 **비교용 원본으로 안전하게 잠금** 보관됩니다."
        )

        with st.form(f"answer_form_{q['id']}"):
            evidence_text = st.text_area(
                "📖 근거가 된 책의 장면·쪽수 또는 인상 깊은 문장 (정독 확인)",
                value=latest.get("evidence_quote", "") if latest else "",
                height=90,
                placeholder="예: 3장(또는 ○○쪽)에서 주인공이 친구를 위해 끝까지 남기로 결심하며 \"...\"라고 말한 장면",
            )
            text = st.text_area(
                "✏️ 내 생각 (1차 해석)",
                value=latest["answer"] if latest else "",
                height=190,
                placeholder="나는 ~라고 생각한다. 왜냐하면 책의 위 장면에서 ~하기 때문이다.",
            )
            saved = st.form_submit_button("저장하기 💾", use_container_width=True)

        if saved:
            cleaned_ev = evidence_text.strip()
            cleaned = text.strip()
            found_pii = pii_guard.detect_pii(f"{cleaned_ev}\n{cleaned}")
            if found_pii:
                st.error(pii_guard.format_pii_warning(found_pii))
            elif len(cleaned_ev) < 10:
                st.warning(
                    f"책의 어느 장면이나 문장을 보고 생각했는지 10자 이상 적어 주세요. (지금 {len(cleaned_ev)}자)"
                )
            elif len(cleaned) < min_len:
                st.warning(f"내 생각을 조금 더 자세히 써 볼까요? 최소 {min_len}자 이상 써 주세요. (지금 {len(cleaned)}자)")
            else:
                db.save_answer(user_id, book["id"], q["id"], cleaned, evidence_quote=cleaned_ev)
                st.success("원문 근거와 1차 생각이 저장되었습니다!")
                latest = db.get_latest_answer(user_id, q["id"])

        if latest:
            st.caption(f"마지막 저장: {latest['created_at'].replace('T', ' ')}")

    st.divider()
    # 설계원리 ①: 자기 읽기·자기 해석 선행 — 답을 저장해야 AI 대화 진입 가능
    if st.button(
        "🤖 소크라테스 AI와 대화하기 →",
        use_container_width=True,
        type="primary",
        disabled=latest is None,
    ):
        go("chat", question_id=q["id"])
        st.rerun()
    if latest is None:
        st.caption("원문 근거와 내 생각을 저장하면 AI와 대화할 수 있어요.")

    # 같은 책의 다음 문제로 이동 (기본 4문항일 때만 표시)
    ids = [x["id"] for x in book["questions"]]
    if q["id"] in ids:
        idx = ids.index(q["id"])
        if idx + 1 < len(ids):
            if st.button("다음 문제로 →", use_container_width=True):
                go("question", question_id=ids[idx + 1])
                st.rerun()
