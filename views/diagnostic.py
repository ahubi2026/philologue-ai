"""views/diagnostic.py — 8단계(고도화 1-②): 사전·사후 독해 수준 진단 미니 테스트

설계 근거:
- 연구문제 3(Etkin et al., 2025; 손혜숙, 2024 QAR): 학습자의 현재 독해 수행을
  사실 확인(Q1) → 추론(Q2) → 숨은 전제(Q3) → 반론·평가(Q4)의 4층위로 진단하여
  초기 비계 수준('basic'/'standard'/'advanced')을 자동 설정한다.
- 낙인 방지 원칙(소논문 III장 4절): 고정 등급이 아니라 '지금 나에게 가장 알맞은
  질문 깊이를 고르기 위한 안내'로 제시하며, 사후 진단을 통해 변화도 추적할 수 있다.
"""
import streamlit as st

import config
import db
from diagnostic_data import DIAGNOSTIC_SETS, score_to_level
from views.state import go


def show_diagnostic() -> None:
    user = st.session_state.user
    user_id = user["id"]
    history = db.get_user_diagnostics(user_id)
    has_pre = any(h["phase"] == "pre" for h in history)

    st.title("🧭 나의 독해 스타일 알아보기 (3분 미니 진단)")
    st.info(
        "이 진단은 성적을 매기는 시험이 아니라, **소크라테스 AI가 나에게 가장 알맞은 깊이의 질문을 던지도록 맞추기 위한 안내**입니다. "
        "짧은 글 한 편을 읽고 4문제에 답해 보세요."
    )

    col_p, col_l = st.columns(2)
    with col_p:
        phase_options = {"pre": "사전 진단 (수업 시작 전)", "post": "사후 진단 (수업 완료 후)"}
        default_phase = "post" if has_pre else "pre"
        phase = st.selectbox(
            "진단 구분",
            options=list(phase_options.keys()),
            index=list(phase_options.keys()).index(default_phase),
            format_func=lambda k: phase_options[k],
            key="diag_phase_sel",
        )
    with col_l:
        school_keys = ["elementary", "middle", "high"]
        school_level = st.selectbox(
            "내 학교급 선택",
            options=school_keys,
            index=1,
            format_func=lambda k: DIAGNOSTIC_SETS[k]["label"],
            key="diag_school_sel",
        )

    dset = DIAGNOSTIC_SETS[school_level]

    # 읽기 지문 카드
    with st.container(border=True):
        st.markdown(f"#### 📖 지문: {dset['title']}")
        st.write(dset["passage"])

    # 4문항 폼
    with st.form(f"diag_form_{school_level}_{phase}"):
        chosen_indices = []
        for idx, q in enumerate(dset["questions"]):
            st.markdown(f"**{q['qar']}**")
            ans_opt = st.radio(
                q["text"],
                options=list(range(len(q["options"]))),
                format_func=lambda i, opts=q["options"]: f"{i + 1}) {opts[i]}",
                index=None,
                key=f"diag_q_{school_level}_{phase}_{idx}",
            )
            chosen_indices.append(ans_opt)
            st.divider()

        col_sub, col_skip = st.columns([3, 1.5])
        with col_sub:
            submitted = st.form_submit_button("진단 결과 확인 및 수준 적용하기 ✅", type="primary", use_container_width=True)
        with col_skip:
            skipped = st.form_submit_button("나중에 하기 (건너뛰기)", use_container_width=True)

    if skipped:
        db.mark_diagnostic_skipped(user_id)
        st.session_state.user["diagnostic_done"] = True
        go("grades")
        st.rerun()

    if submitted:
        if any(c is None for c in chosen_indices):
            st.warning("4문제에 모두 답을 선택해 주세요.")
        else:
            score = 0
            details = []
            for idx, (q, c_idx) in enumerate(zip(dset["questions"], chosen_indices), start=1):
                correct = c_idx == q["answer_idx"]
                if correct:
                    score += 1
                details.append(
                    {
                        "q_no": idx,
                        "qar": q["qar"],
                        "selected": c_idx,
                        "correct_idx": q["answer_idx"],
                        "is_correct": correct,
                    }
                )
            assigned = score_to_level(score)
            db.save_diagnostic_result(
                user_id=user_id,
                phase=phase,
                school_level=school_level,
                score=score,
                max_score=len(dset["questions"]),
                assigned_level=assigned,
                answers_detail=details,
            )
            st.session_state.user["reading_level"] = assigned
            st.session_state.user["diagnostic_done"] = True
            st.session_state["diag_last_result"] = {
                "score": score,
                "max_score": len(dset["questions"]),
                "assigned": assigned,
                "school_level": school_level,
                "details": details,
            }
            st.rerun()

    # 방금 제출한 결과 및 문항별 해설 표시
    last_res = st.session_state.get("diag_last_result")
    if last_res:
        lv_ko = config.READING_LEVELS.get(last_res["assigned"], last_res["assigned"])
        st.success(
            f"🎉 진단 완료! **{last_res['score']} / {last_res['max_score']}점** — "
            f"맞춤 질문 수준이 **`{lv_ko}`**(으)로 자동 설정되었습니다."
        )
        res_set = DIAGNOSTIC_SETS[last_res["school_level"]]
        with st.expander("📘 문항별 해설 보기", expanded=True):
            for q, det in zip(res_set["questions"], last_res["details"]):
                mark = "✅ 정답" if det["is_correct"] else "❌ 다시 확인"
                st.markdown(f"**{q['qar']}** — {mark}")
                st.caption(q["explanation"])
        if st.button("📚 도서 선택하고 독서 시작하기 →", type="primary", use_container_width=True):
            del st.session_state["diag_last_result"]
            go("grades")
            st.rerun()

    # 이전 진단 이력 (사전 → 사후 변화 비교)
    if history:
        st.divider()
        st.markdown("##### 📊 나의 독해 진단 기록")
        h_rows = [
            {
                "구분": "사전 진단" if h["phase"] == "pre" else "사후 진단",
                "학교급": config.SCHOOL_LEVEL_LABELS.get(h["school_level"], h["school_level"]),
                "점수": f"{h['score']} / {h['max_score']}",
                "배정 수준": config.READING_LEVELS.get(h["assigned_level"], h["assigned_level"]),
                "일시": h["created_at"].replace("T", " "),
            }
            for h in history
        ]
        st.dataframe(h_rows, use_container_width=True, hide_index=True)
        if not last_res and st.button("← 학년 선택으로 돌아가기", use_container_width=True):
            go("grades")
            st.rerun()
