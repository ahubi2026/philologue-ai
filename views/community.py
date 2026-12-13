"""views/community.py — 2단계(v2.0) 정인선(2010)·한혜경(2025): 학급 탐구공동체 토론 보드

AI와의 1:1 문답을 넘어, 학생들이 성찰일지에서 만든 토론 질문과 최종 판단을
익명으로 서로 공유하고, 오늘의 교실 토론 안건을 추천(투표)하며,
공감·반론·꼬리질문 한 줄을 주고받는 인간 탐구공동체 공간이다.
"""
import streamlit as st

import catalog
import config
import db
import pii_guard
from views.state import go


def _book_title_label(book_id: str) -> str:
    grade, book = catalog.get_book_by_id(book_id)
    if grade and book:
        return f"[{grade['name']}] {book['title']}"
    return book_id


def show_community() -> None:
    user = st.session_state.user
    user_id = user["id"]

    st.title("🗣️ 학급 탐구공동체 토론 보드")
    st.caption(
        "친구들이 책을 읽고 만든 토론 질문을 익명으로 살펴보세요. "
        "함께 이야기해 보고 싶은 질문에 추천을 누르고, 공감·반론·꼬리질문을 한 줄 남겨 보아요."
    )

    if st.button("← 학년 선택으로 돌아가기"):
        go("grades", grade_id=None, book_id=None, question_id=None)
        st.rerun()

    all_items = db.list_community_board_items(book_id=None, viewer_user_id=user_id)
    if not all_items:
        st.info(
            "아직 학급에 등록된 토론 질문이 없어요. "
            "책을 고르고 소크라테스 AI와 대화한 뒤 **성찰일지**에 나만의 토론 질문을 작성하면 이곳에 올라옵니다!"
        )
        return

    # 도서 필터 (성찰일지에서 바로 넘어온 book_id가 있으면 기본 선택)
    book_ids = sorted({item["book_id"] for item in all_items})
    options = ["ALL"] + book_ids
    default_bid = st.session_state.get("book_id")
    default_idx = options.index(default_bid) if default_bid in options else 0

    chosen_bid = st.selectbox(
        "도서별 토론 보드 보기",
        options=options,
        index=default_idx,
        format_func=lambda x: "📚 전체 도서 모아보기" if x == "ALL" else _book_title_label(x),
        key="community_book_filter",
    )

    items = all_items if chosen_bid == "ALL" else [x for x in all_items if x["book_id"] == chosen_bid]
    if not items:
        st.info("선택한 도서에는 아직 토론 질문이 없습니다.")
        return

    # 🏆 오늘의 교실 토론 안건 Top 3 (추천 수 기준)
    top_items = items[:3]
    st.subheader("🏆 오늘의 교실 토론 안건 Top 3")
    cols = st.columns(len(top_items))
    for rank, (col, item) in enumerate(zip(cols, top_items), start=1):
        with col:
            with st.container(border=True):
                st.markdown(f"**#{rank} · 👍 {item['vote_count']}표 · 💬 댓글 {item['comment_count']}**")
                st.write(item["discussion_question"])
                st.caption(f"{_book_title_label(item['book_id'])} · {item['anon_id']}")

    st.divider()
    st.subheader(f"💬 전체 토론 질문 ({len(items)}건)")

    resp_keys = list(config.COMMUNITY_RESPONSE_TYPES.keys())
    for item in items:
        rid = item["reflection_id"]
        is_mine = item["user_id"] == user_id
        author_tag = f"{item['anon_id']} (내 질문)" if is_mine else item["anon_id"]

        with st.container(border=True):
            head_l, head_r = st.columns([4, 1])
            with head_l:
                st.markdown(f"#### 💬 {item['discussion_question']}")
                st.caption(
                    f"작성자: **{author_tag}**  ·  {_book_title_label(item['book_id'])}  ·  "
                    f"생각 변화: `{item['changed_mind'] or '기록됨'}`"
                )
            with head_r:
                vote_label = f"👍 추천됨 ({item['vote_count']})" if item["voted_by_me"] else f"👍 추천 ({item['vote_count']})"
                if st.button(
                    vote_label,
                    key=f"vote_{rid}",
                    type="primary" if item["voted_by_me"] else "secondary",
                    use_container_width=True,
                ):
                    db.toggle_community_vote(rid, user_id)
                    st.rerun()

            with st.expander("📝 이 독자의 최종 판단 요약 보기", expanded=False):
                st.write(item["final_judgment"])

            # 기존 동료 댓글 목록
            if item["comments"]:
                for c in item["comments"]:
                    r_label = config.COMMUNITY_RESPONSE_TYPES.get(c["response_type"], c["response_type"])
                    st.markdown(f"> **{r_label}** · `{c['anon_id']}`: {c['content']}")

            # 한 줄 공감·반론·꼬리질문 남기기
            with st.expander(f"✍️ 한 줄 의견 남기기 (현재 {item['comment_count']}개)", expanded=False):
                with st.form(f"cmt_form_{rid}", clear_on_submit=True):
                    r_type = st.radio(
                        "의견 유형",
                        options=resp_keys,
                        horizontal=True,
                        format_func=lambda k: config.COMMUNITY_RESPONSE_TYPES[k],
                        key=f"cmt_type_{rid}",
                    )
                    cmt_text = st.text_area(
                        "내 의견 (근거를 담아 존중하는 말투로 적어 주세요)",
                        height=72,
                        placeholder="예: 나도 그 의견에 공감하지만, 다른 인물 입장에서는 또 다르게 볼 수도 있지 않을까?",
                        key=f"cmt_txt_{rid}",
                    )
                    posted = st.form_submit_button("의견 등록하기", use_container_width=True)
                if posted:
                    cleaned = cmt_text.strip()
                    found_pii = pii_guard.detect_pii(cleaned)
                    if found_pii:
                        st.error(pii_guard.format_pii_warning(found_pii))
                    elif len(cleaned) < 5:
                        st.warning("의견을 5자 이상으로 또렷하게 적어 주세요.")
                    else:
                        db.add_community_comment(rid, user_id, r_type, cleaned)
                        st.success("탐구공동체 의견이 등록되었습니다!")
                        st.rerun()
