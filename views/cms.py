"""views/cms.py — 8단계(고도화 1-①): 교사용 도서·문항 관리 UI (CMS)

- 기본 60권(books.json)은 유지하면서, 교사가 웹 대시보드에서 직접 새 도서와 4단계 문항을
  추가하거나 기존 도서의 문항·맥락(context_for_ai)·공개 여부를 DB(SQLite/Supabase)에 저장한다.
- AI 4단계 질문 초안 생성 보조 기능을 제공하되, 최종 검토와 저장은 교사가 직접 수행한다.
"""
import streamlit as st

import catalog
import config
import db
import llm_client

SOURCE_BADGE = {
    "base": "기본 60권",
    "override": "교사 수정됨",
    "custom": "교사 추가",
}


def _default_difficulty_for_grade(grade: dict) -> str:
    lv = catalog.infer_school_level(grade)
    if lv == "elementary":
        return "basic"
    if lv == "high":
        return "advanced"
    return "standard"


def _render_add_book(grades: list[dict], teacher_user_id: int) -> None:
    st.markdown("##### 새 도서 및 4단계 소크라테스 문항 등록")
    st.caption("등록된 도서는 DB에 영구 저장되며, 공개 설정 시 학생 화면에 즉시 나타납니다.")

    grade_map = {g["name"]: g for g in grades}
    chosen_gname = st.selectbox("대상 학년 선택", list(grade_map.keys()), key="cms_add_grade")
    grade = grade_map[chosen_gname]
    next_bid, next_sess = catalog.next_book_id_and_session(grade["id"])

    col1, col2, col3 = st.columns([1, 2, 2])
    with col1:
        session_no = st.number_input("차시 번호", min_value=1, max_value=99, value=next_sess, step=1, key="cms_add_sess")
    with col2:
        title = st.text_input("도서명 (필수)", placeholder="예: 데미안", key="cms_add_title")
    with col3:
        theme = st.text_input("차시 주제 (필수)", placeholder="예: 자아 찾기와 성장의 고통", key="cms_add_theme")

    col4, col5, col6, col7 = st.columns([2, 2, 2, 1.5])
    with col4:
        author = st.text_input("저자", placeholder="예: 헤르만 헤세", key="cms_add_author")
    with col5:
        publisher = st.text_input("출판사 (선택)", placeholder="예: 민음사", key="cms_add_pub")
    with col6:
        focus = st.text_input("중점 사고력", placeholder="예: 해석·평가·자기조절", key="cms_add_focus")
    with col7:
        lv_keys = list(config.READING_LEVELS.keys())
        default_lv = _default_difficulty_for_grade(grade)
        difficulty = st.selectbox(
            "권장 난이도",
            options=lv_keys,
            index=lv_keys.index(default_lv),
            format_func=lambda k: config.READING_LEVELS[k],
            key="cms_add_diff",
        )

    context_for_ai = st.text_area(
        "교사 검증 핵심 맥락 (context_for_ai — AI 환각 방지용)",
        height=90,
        placeholder="핵심 줄거리, 주요 인물, 논쟁적 쟁점을 2~4문장으로 적어 두면 AI가 책 밖의 내용을 지어내는 오류를 줄일 수 있습니다.",
        key="cms_add_ctx",
    )

    is_active = st.checkbox("저장 즉시 학생 화면에 공개하기", value=True, key="cms_add_active")

    st.divider()
    st.markdown("##### 🤔 4단계 소크라테스 문항 작성")
    st.caption(f"부여될 도서 코드: `{next_bid}` (문항 코드 `{next_bid}-q1` ~ `q4`)")
    if st.button("🤖 AI로 4단계 질문 초안 만들기", use_container_width=True, key="cms_btn_ai_draft"):
        if not title.strip():
            st.warning("먼저 도서명을 입력해 주세요.")
        else:
            pref = st.session_state.get("llm_provider", config.DEFAULT_LLM_PROVIDER)
            with st.spinner("교사 검토용 4단계 문항 초안을 생성하고 있어요..."):
                drafts, used_model = llm_client.generate_book_question_drafts(
                    grade_name=grade["name"],
                    title=title.strip(),
                    author=author.strip(),
                    theme=theme.strip(),
                    focus=focus.strip(),
                    context_for_ai=context_for_ai.strip(),
                    preferred_provider=pref,
                )
            for idx, d_txt in enumerate(drafts, start=1):
                st.session_state[f"cms_add_q{idx}"] = d_txt
            st.session_state["cms_draft_notice"] = f"AI({used_model})가 4단계 초안을 채웠습니다. 아래 내용을 직접 검토·수정한 뒤 저장하세요."
            st.rerun()

    if st.session_state.get("cms_draft_notice"):
        st.info(st.session_state["cms_draft_notice"])

    q_texts = []
    for idx, stg in enumerate(catalog.STAGES_ORDER, start=1):
        color = config.STAGE_COLOR.get(stg, "gray")
        st.markdown(f":{color}[**{idx}. {stg}**]")
        q_val = st.text_area(
            f"{idx}. {stg}",
            key=f"cms_add_q{idx}",
            height=78,
            placeholder=f"{stg} 단계의 열린 질문을 입력하세요.",
            label_visibility="collapsed",
        )
        q_texts.append(q_val.strip())

    if st.button("💾 새 도서·문항 저장하기", type="primary", use_container_width=True, key="cms_save_new"):
        if not title.strip() or not theme.strip():
            st.error("도서명과 차시 주제는 필수 입력 항목입니다.")
        elif any(len(qt) < 6 for qt in q_texts):
            st.error("4단계 문항을 모두 6자 이상으로 입력해 주세요.")
        else:
            questions = [
                {"id": f"{next_bid}-q{i}", "stage": catalog.STAGES_ORDER[i - 1], "text": qt}
                for i, qt in enumerate(q_texts, start=1)
            ]
            db.upsert_custom_book(
                book_id=next_bid,
                grade_id=grade["id"],
                session=int(session_no),
                theme=theme.strip(),
                title=title.strip(),
                author=author.strip(),
                publisher=publisher.strip(),
                focus=focus.strip() or "비판적 사고",
                difficulty=difficulty,
                context_for_ai=context_for_ai.strip(),
                questions=questions,
                is_active=is_active,
                is_override=False,
                created_by=teacher_user_id,
            )
            catalog.invalidate_custom_books_cache()
            # 입력 상태 초기화
            for k in (
                "cms_add_title", "cms_add_theme", "cms_add_author", "cms_add_pub",
                "cms_add_focus", "cms_add_ctx", "cms_add_q1", "cms_add_q2",
                "cms_add_q3", "cms_add_q4", "cms_draft_notice",
            ):
                if k in st.session_state:
                    del st.session_state[k]
            st.success(f"『{title.strip()}』({next_bid}) 도서와 4단계 문항이 저장되었습니다!")
            st.rerun()


def _render_edit_books(grades: list[dict], teacher_user_id: int) -> None:
    st.markdown("##### 기존 도서 수정 및 수업 공개/숨김 관리")
    st.caption(
        "이번 시범수업에 사용할 책만 '공개'로 두고 나머지를 '숨김' 처리할 수 있습니다. "
        "도서를 숨기거나 문항 문구를 수정해도 기존 학생의 답안·대화 로그는 안전하게 보존됩니다."
    )

    grade_map = {g["name"]: g for g in grades}
    chosen_gname = st.selectbox("관리할 학년 선택", list(grade_map.keys()), key="cms_edit_grade")
    grade = grade_map[chosen_gname]
    books = grade["books"]

    if not books:
        st.info("이 학년에 등록된 도서가 없습니다.")
        return

    # 요약표
    rows = [
        {
            "코드": b["id"],
            "차시": b["session"],
            "도서명": b["title"],
            "주제": b["theme"],
            "난이도": config.READING_LEVELS.get(b.get("difficulty", "standard"), "표준"),
            "출처": SOURCE_BADGE.get(b.get("_source", "base"), "기본 60권"),
            "학생 공개": "공개" if b.get("is_active", True) else "숨김",
        }
        for b in books
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)

    st.divider()
    book_opt_map = {
        f"[{b['session']}차시] {b['title']} ({b['id']}) — {'공개' if b.get('is_active', True) else '숨김'}": b
        for b in books
    }
    chosen_blabel = st.selectbox("편집할 도서 선택", list(book_opt_map.keys()), key="cms_edit_book_sel")
    book = book_opt_map[chosen_blabel]
    bid = book["id"]
    is_base = bid in catalog.get_base_book_ids()

    with st.form(f"cms_edit_form_{bid}"):
        e_active = st.checkbox("학생 화면에 공개 (체크 해제 시 숨김)", value=bool(book.get("is_active", True)))
        c1, c2, c3 = st.columns([1, 2, 2])
        with c1:
            e_sess = st.number_input("차시", min_value=1, max_value=99, value=int(book["session"]), step=1)
        with c2:
            e_title = st.text_input("도서명", value=book["title"])
        with c3:
            e_theme = st.text_input("주제", value=book["theme"])

        c4, c5, c6, c7 = st.columns([2, 2, 2, 1.5])
        with c4:
            e_author = st.text_input("저자", value=book.get("author", ""))
        with c5:
            e_pub = st.text_input("출판사", value=book.get("publisher", ""))
        with c6:
            e_focus = st.text_input("중점 사고력", value=book.get("focus", ""))
        with c7:
            lv_keys = list(config.READING_LEVELS.keys())
            cur_diff = book.get("difficulty", "standard")
            if cur_diff not in lv_keys:
                cur_diff = "standard"
            e_diff = st.selectbox(
                "난이도",
                options=lv_keys,
                index=lv_keys.index(cur_diff),
                format_func=lambda k: config.READING_LEVELS[k],
            )

        e_ctx = st.text_area("교사 검증 핵심 맥락 (context_for_ai)", value=book.get("context_for_ai", ""), height=90)

        st.markdown("**4단계 문항 편집** *(기존 문항 ID는 그대로 유지됩니다)*")
        e_q_list = []
        existing_qs = book.get("questions", [])
        for idx, stg in enumerate(catalog.STAGES_ORDER):
            cur_q = existing_qs[idx] if idx < len(existing_qs) else {"id": f"{bid}-q{idx + 1}", "stage": stg, "text": ""}
            q_txt = st.text_area(f"{idx + 1}. {stg} ({cur_q['id']})", value=cur_q.get("text", ""), height=78)
            e_q_list.append({"id": cur_q["id"], "stage": stg, "text": q_txt.strip()})

        save_btn = st.form_submit_button("💾 수정사항 저장하기", type="primary", use_container_width=True)

    if save_btn:
        if not e_title.strip() or not e_theme.strip():
            st.error("도서명과 주제는 비워 둘 수 없습니다.")
        elif any(len(q["text"]) < 6 for q in e_q_list):
            st.error("4단계 문항은 모두 6자 이상 입력해 주세요.")
        else:
            db.upsert_custom_book(
                book_id=bid,
                grade_id=grade["id"],
                session=int(e_sess),
                theme=e_theme.strip(),
                title=e_title.strip(),
                author=e_author.strip(),
                publisher=e_pub.strip(),
                focus=e_focus.strip(),
                difficulty=e_diff,
                context_for_ai=e_ctx.strip(),
                questions=e_q_list,
                is_active=e_active,
                is_override=is_base,
                created_by=teacher_user_id,
            )
            catalog.invalidate_custom_books_cache()
            st.success(f"『{e_title.strip()}』({bid}) 수정사항이 저장되었습니다!")
            st.rerun()

    # 출처별 원복 또는 삭제 버튼
    src = book.get("_source", "base")
    if src == "override":
        if st.button("↩️ 이 도서를 기본 60권 원본으로 되돌리기", key=f"reset_{bid}"):
            db.delete_custom_book(bid)
            catalog.invalidate_custom_books_cache()
            st.success("기본 원본 도서 내용과 공개 상태로 되돌렸습니다.")
            st.rerun()
    elif src == "custom":
        if st.button("🗑️ 이 커스텀 도서 삭제하기", key=f"del_{bid}"):
            db.delete_custom_book(bid)
            catalog.invalidate_custom_books_cache()
            st.success(f"교사 추가 도서({bid})를 삭제했습니다.")
            st.rerun()


def show_book_manager() -> None:
    st.subheader("📚 도서·문항 관리 (CMS)")
    grades = catalog.get_grades(include_inactive=True)
    total_books = sum(len(g["books"]) for g in grades)
    active_books = sum(1 for g in grades for b in g["books"] if b.get("is_active", True))
    custom_cnt = sum(1 for g in grades for b in g["books"] if b.get("_source") == "custom")
    override_cnt = sum(1 for g in grades for b in g["books"] if b.get("_source") == "override")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("전체 도서", f"{total_books}권")
    c2.metric("학생 공개 중", f"{active_books}권")
    c3.metric("교사 추가 도서", f"{custom_cnt}권")
    c4.metric("교사 수정 도서", f"{override_cnt}권")

    teacher_uid = st.session_state.user["id"] if st.session_state.get("user") else None
    sub_add, sub_edit = st.tabs(["➕ 새 도서·문항 추가", "✏️ 기존 도서 수정 · 공개/숨김"])
    with sub_add:
        _render_add_book(grades, teacher_uid)
    with sub_edit:
        _render_edit_books(grades, teacher_uid)
