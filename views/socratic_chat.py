"""views/socratic_chat.py — 5단계: 소크라테스 AI 대화 화면"""
import streamlit as st

import catalog
import config
import db
import llm_client
import pii_guard
import prompts
from views.state import go


def _build_api_history(logs: list[dict], first_answer: str) -> list[dict]:
    """DB 로그를 LLM API messages 형식으로 변환한다.

    DB의 첫 assistant 메시지 앞에 내부 트리거(user)를 붙여
    Gemini/OpenAI 모두 user → assistant 교대 규칙을 안전하게 지키도록 한다.
    """
    messages = [{"role": "user", "content": prompts.build_opening_user_trigger(first_answer)}]
    for row in logs:
        messages.append({"role": row["role"], "content": row["content"]})
    return messages


def show_chat() -> None:
    book = catalog.get_book(st.session_state.grade_id, st.session_state.book_id)
    q = catalog.get_question(st.session_state.grade_id, st.session_state.book_id, st.session_state.question_id)
    if book is None or q is None:
        go("book")
        st.rerun()

    user = st.session_state.user
    user_id = user["id"]
    reading_level = user.get("reading_level", "standard")
    level_label = config.READING_LEVELS.get(reading_level, "표준")

    # 설계원리 ①: 1차 해석이 저장되어 있지 않으면 4단계로 돌려보낸다
    latest_answer = db.get_latest_answer(user_id, q["id"])
    if latest_answer is None:
        st.warning("AI와 대화하기 전에 먼저 내 생각을 저장해 주세요.")
        go("question", question_id=q["id"])
        st.rerun()

    # 2-① 김종윤(2025)·Bastani(2025): 첫 AI 대화 진입 시 1차 해석 원본 기준선(Baseline) 잠금
    baseline_answer = db.lock_baseline_answer(user_id, q["id"]) or latest_answer
    first_answer_text = baseline_answer["answer"]
    evidence_quote = baseline_answer.get("evidence_quote", "")

    # 2-⑤ 연구·수업 통제 설정 조회 (교사 잠금 시 지정 엔진 및 수준별 턴 상한 적용)
    ctrl = db.get_research_control_settings()
    is_student = user.get("role") != "teacher"
    if is_student and ctrl["research_lock_mode"]:
        preferred_provider = ctrl["locked_provider"]
    else:
        preferred_provider = st.session_state.get("llm_provider", config.DEFAULT_LLM_PROVIDER)
    active_provider, active_model, fallback_notice = llm_client.resolve_provider(preferred_provider)
    prompt_version = ctrl["prompt_version"]

    # 상단 내비게이션
    nav_l, nav_r = st.columns(2)
    with nav_l:
        if st.button("← 1차 생각(원본) 보기", use_container_width=True):
            go("question", question_id=q["id"])
            st.rerun()
    with nav_r:
        if st.button("📚 생각해볼 문제 목록", use_container_width=True):
            go("book")
            st.rerun()

    st.caption(f"{book['title']} · {q['stage']}")
    st.subheader(f"🤖 {q['text']}")

    # 현재 모드 및 턴·일일 사용량 상태 배지
    logs = db.get_chat_logs(user_id, q["id"])
    user_turns = sum(1 for row in logs if row["role"] == "user")
    if ctrl["adaptive_turn_cap"]:
        max_turns = config.MAX_TURNS_BY_LEVEL.get(reading_level, config.MAX_CHAT_TURNS)
    else:
        max_turns = config.MAX_CHAT_TURNS
    provider_label = config.LLM_PROVIDERS.get(active_provider, active_provider)

    daily_limit = config.DAILY_AI_QUOTA
    today_calls = db.count_today_ai_calls(user_id) if (is_student and daily_limit > 0) else 0
    quota_exceeded = is_student and daily_limit > 0 and active_provider != "demo" and today_calls >= daily_limit

    quota_part = (
        f"  |  오늘 AI 사용: **{today_calls} / {daily_limit}회**"
        if (is_student and daily_limit > 0)
        else ""
    )
    st.caption(
        f"엔진: **{provider_label}** (`{active_model}`)  |  "
        f"독해 수준: **{level_label}**  |  "
        f"대화 진행: **{user_turns} / {max_turns}턴**"
        f"{quota_part}"
    )
    if ctrl["adaptive_turn_cap"] and reading_level == "advanced":
        st.caption("💡 심화 수준은 과도한 AI 개입을 줄이기 위해 핵심 반론 중심 최대 4턴으로 운영됩니다. (Etkin 외, 2025)")
    if fallback_notice:
        st.info(f"ℹ️ {fallback_notice} (실제 API를 쓰려면 `philologue/.env`에 키를 입력하세요.)")

    # 1차 해석 고정 비교 카드 (원본 잠금)
    with st.expander("🔒 내가 먼저 쓴 1차 생각 원본 보기 (잠금 보존)", expanded=True):
        if evidence_quote:
            st.markdown(f"**📖 내가 찾은 원문 근거:** {evidence_quote}")
        st.write(first_answer_text)
        st.caption(f"원본 저장 시각: {baseline_answer['created_at'].replace('T', ' ')}")

    st.caption("🔒 대화창에 실명·학교·연락처 등 개인정보를 입력하지 마세요. (자동 감지 시 전송이 차단됩니다)")

    # 최초 진입 시 AI의 첫 소크라테스 질문 자동 생성 (실시간 스트리밍)
    if not logs:
        if quota_exceeded:
            st.warning(
                f"오늘의 AI 대화 한도({daily_limit}회)를 모두 사용했어요. "
                "내일 다시 이어서 대화하거나, 사이드바에서 **데모(모의) 모드**로 연습할 수 있어요."
            )
            return
        sys_prompt = prompts.build_system_prompt(
            book=book,
            question=q,
            first_answer=first_answer_text,
            reading_level=reading_level,
            turn_no=0,
            max_turns=max_turns,
            evidence_quote=evidence_quote,
        )
        opening_messages = [{"role": "user", "content": prompts.build_opening_user_trigger(first_answer_text)}]
        try:
            stream_iter, stream_meta, _ = llm_client.stream_socratic_reply(
                system_prompt=sys_prompt,
                messages=opening_messages,
                preferred_provider=preferred_provider,
                book=book,
                question=q,
                first_answer=first_answer_text,
                reading_level=reading_level,
                turn_no=0,
                max_turns=max_turns,
            )
            with st.chat_message("assistant", avatar="🤖"):
                reply_raw = st.write_stream(stream_iter)
            reply = str(reply_raw or "").strip()
            if not reply:
                raise RuntimeError("AI가 빈 응답을 반환했습니다.")
            used_model = stream_meta.get("model", active_model)
            db.save_chat_message(
                user_id=user_id,
                book_id=book["id"],
                question_id=q["id"],
                role="assistant",
                content=reply,
                turn_no=0,
                reading_level=reading_level,
                model_name=used_model,
                prompt_version=prompt_version,
            )
            st.rerun()
        except Exception as exc:
            st.error(f"AI 응답을 불러오지 못했습니다: {exc}")
            st.info("사이드바에서 **데모(모의) 모드**로 전환하면 API 키 없이도 바로 테스트할 수 있습니다.")
            return

    # 대화 내역 렌더링 (+ 허준행 2025·한혜경 2025 메타 독자 비평 카드)
    err_keys = list(config.AI_ERROR_TYPES.keys())
    for row in logs:
        avatar = "🤖" if row["role"] == "assistant" else "🧑‍🎓"
        with st.chat_message(row["role"], avatar=avatar):
            st.write(row["content"])
            if row["role"] == "assistant":
                flagged = bool(row["flagged_error"])
                cur_err_type = row.get("error_type") or "hallucination"
                if cur_err_type not in err_keys:
                    cur_err_type = "hallucination"
                cur_err_note = row.get("error_note") or ""

                if flagged:
                    err_label = config.AI_ERROR_TYPES.get(cur_err_type, "오류·편향 의심")
                    note_preview = f" — {cur_err_note}" if cur_err_note else ""
                    st.warning(f"📌 **메타 독자 비평 기록됨** (`{err_label}`){note_preview}")

                exp_label = (
                    "✏️ 내 메타 독자 비평 수정·취소"
                    if flagged
                    else "🔍 메타 독자 점검: AI 답변에 오류·아첨·비약이 있나요?"
                )
                with st.expander(exp_label, expanded=False):
                    with st.form(f"critique_form_{row['id']}"):
                        chosen_type = st.radio(
                            "어떤 점이 이상하거나 아쉬웠나요?",
                            options=err_keys,
                            index=err_keys.index(cur_err_type),
                            format_func=lambda k: config.AI_ERROR_TYPES[k],
                            key=f"err_type_{row['id']}",
                        )
                        note_val = st.text_area(
                            "원문과 대조한 내 생각·근거 1문장 (선택 또는 권장)",
                            value=cur_err_note,
                            height=70,
                            placeholder="예: 책 42쪽에서는 주인공이 도망치지 않았는데, AI가 도망쳤다고 잘못 말했어요.",
                            key=f"err_note_{row['id']}",
                        )
                        c_save, c_clear = st.columns(2)
                        with c_save:
                            save_crit = st.form_submit_button("비평 기록 저장 📌", use_container_width=True)
                        with c_clear:
                            clear_crit = st.form_submit_button("표시 취소", use_container_width=True, disabled=not flagged)
                    if save_crit:
                        cleaned_note = note_val.strip()
                        found_pii = pii_guard.detect_pii(cleaned_note)
                        if found_pii:
                            st.error(pii_guard.format_pii_warning(found_pii))
                        else:
                            db.save_error_critique(row["id"], user_id, chosen_type, cleaned_note)
                            st.success("메타 독자 비평이 기록되었습니다!")
                            st.rerun()
                    elif clear_crit and flagged:
                        db.clear_error_critique(row["id"], user_id)
                        st.rerun()

    # 입력창 또는 대화 종료/한도 초과 안내
    if user_turns >= max_turns:
        st.success(
            f"이 문항의 소크라테스 대화({max_turns}턴)를 마쳤어요! "
            "이제 아래 버튼을 눌러 AI 도움 없이 최종 판단과 성찰일지를 정리해 보세요."
        )
    elif quota_exceeded:
        st.warning(
            f"오늘의 AI 대화 한도({daily_limit}회)를 모두 사용했어요. "
            "지금까지 나눈 대화를 바탕으로 아래에서 **최종 판단·성찰일지**를 정리하거나, "
            "사이드바에서 **데모(모의) 모드**로 연습을 이어갈 수 있어요."
        )
    else:
        user_input = st.chat_input("책의 장면이나 이유를 떠올리며 내 생각을 적어 보세요...")
        if user_input and user_input.strip():
            cleaned = user_input.strip()
            found_pii = pii_guard.detect_pii(cleaned)
            if found_pii:
                st.error(pii_guard.format_pii_warning(found_pii))
            else:
                next_turn = user_turns + 1
                sys_prompt = prompts.build_system_prompt(
                    book=book,
                    question=q,
                    first_answer=first_answer_text,
                    reading_level=reading_level,
                    turn_no=next_turn,
                    max_turns=max_turns,
                    evidence_quote=evidence_quote,
                )
                api_messages = _build_api_history(logs, first_answer_text)
                api_messages.append({"role": "user", "content": cleaned})
                try:
                    with st.chat_message("user", avatar="🧑‍🎓"):
                        st.write(cleaned)
                    stream_iter, stream_meta, _ = llm_client.stream_socratic_reply(
                        system_prompt=sys_prompt,
                        messages=api_messages,
                        preferred_provider=preferred_provider,
                        book=book,
                        question=q,
                        first_answer=first_answer_text,
                        reading_level=reading_level,
                        turn_no=next_turn,
                        max_turns=max_turns,
                    )
                    with st.chat_message("assistant", avatar="🤖"):
                        reply_raw = st.write_stream(stream_iter)
                    reply = str(reply_raw or "").strip()
                    if not reply:
                        raise RuntimeError("AI가 빈 응답을 반환했습니다.")
                    used_model = stream_meta.get("model", active_model)
                    db.save_chat_message(
                        user_id=user_id,
                        book_id=book["id"],
                        question_id=q["id"],
                        role="user",
                        content=cleaned,
                        turn_no=next_turn,
                        reading_level=reading_level,
                        model_name="",
                        prompt_version=prompt_version,
                    )
                    db.save_chat_message(
                        user_id=user_id,
                        book_id=book["id"],
                        question_id=q["id"],
                        role="assistant",
                        content=reply,
                        turn_no=next_turn,
                        reading_level=reading_level,
                        model_name=used_model,
                        prompt_version=prompt_version,
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"AI 응답 생성 중 오류가 발생했습니다: {exc}")
                    st.info("사이드바에서 **데모(모의) 모드**로 전환하거나 API 키/네트워크 상태를 확인해 주세요.")

    st.divider()
    # 6단계 성찰일지로 이동 (최소 1턴 이상 대화 후 활성화)
    can_reflect = user_turns >= 1
    if st.button(
        "📝 최종 판단·성찰일지 쓰기 →",
        type="primary",
        use_container_width=True,
        disabled=not can_reflect,
    ):
        go("reflection", question_id=q["id"])
        st.rerun()
    if not can_reflect:
        st.caption("소크라테스 AI의 질문에 최소 1번 이상 답한 뒤 최종 판단을 정리할 수 있어요.")

    # 다음 문제 이동 (기본 4문항일 때만 표시)
    ids = [x["id"] for x in book["questions"]]
    if q["id"] in ids:
        idx = ids.index(q["id"])
        if idx + 1 < len(ids):
            if st.button("다음 문제로 →", use_container_width=True):
                go("question", question_id=ids[idx + 1])
                st.rerun()

    with st.expander("🔍 교사·연구자 확인용: 현재 적용된 소크라테스 프롬프트 보기", expanded=False):
        preview_prompt = prompts.build_system_prompt(
            book=book,
            question=q,
            first_answer=first_answer_text,
            reading_level=reading_level,
            turn_no=user_turns,
            max_turns=max_turns,
            evidence_quote=evidence_quote,
        )
        st.code(preview_prompt, language="text")
