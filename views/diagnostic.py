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
from views.state import go

DIAGNOSTIC_SETS = {
    "elementary": {
        "label": "초등학교 (초5~6)",
        "title": "우산이 하나뿐인 날",
        "passage": (
            "갑자기 소나기가 쏟아지던 하굣길에 지민이는 우산이 없는 민수에게 자기 우산을 함께 쓰자고 했다. "
            "집으로 가는 길은 두 갈래였다. 지민이 집으로 가면 5분 만에 도착하지만 민수는 10분을 더 걸어야 했고, "
            "민수 집 쪽으로 돌아가면 지민이가 비를 조금 맞으며 15분을 걸어야 했다. "
            "지민이는 잠깐 망설이다가 \"우리 중간에 있는 도서관 처마 밑에서 비가 잦아들 때까지 기다렸다가 같이 가자\"고 제안했다. "
            "민수는 \"네가 빨리 가야 하면 먼저 가도 괜찮아\"라고 말했지만, 지민이는 웃으며 \"혼자 빨리 가는 것보다 같이 덜 젖는 쪽이 낫지\"라고 답했다."
        ),
        "questions": [
            {
                "qar": "1. 사실 확인 (바로 거기에)",
                "text": "지민이가 민수에게 마지막으로 제안한 방법은 무엇인가요?",
                "options": [
                    "지민이 집으로 먼저 가서 우산을 하나 더 가져오자고 했다.",
                    "중간에 있는 도서관 처마 밑에서 비가 잦아들 때까지 기다리자고 했다.",
                    "민수에게 자기 우산을 전부 빌려주고 혼자 뛰어가겠다고 했다.",
                    "선생님께 전화해 학교에 다시 돌아가자고 했다.",
                ],
                "answer_idx": 1,
                "explanation": "지문 넷째 문장에 '중간에 있는 도서관 처마 밑에서 비가 잦아들 때까지 기다렸다가 같이 가자'고 명시되어 있습니다.",
            },
            {
                "qar": "2. 추론 (생각하고 찾기)",
                "text": "지민이가 두 갈래 길 중 어느 한쪽을 바로 고르지 않고 도서관에서 기다리자고 한 이유로 가장 알맞은 것은?",
                "options": [
                    "도서관에서 빌려야 할 숙제 책이 갑자기 떠올랐기 때문이다.",
                    "둘 중 한 사람이 일방적으로 크게 손해 보지 않으면서 함께 덜 젖는 절충안을 찾았기 때문이다.",
                    "민수와 같은 방향으로 가는 길을 잘 몰라서 헤맸기 때문이다.",
                    "비 오는 날에는 원래 학교 밖으로 나가면 안 되기 때문이다.",
                ],
                "answer_idx": 1,
                "explanation": "두 선택지 모두 한쪽이 크게 불편한 상황과 '같이 덜 젖는 쪽이 낫지'라는 말을 연결하면 공정한 절충안을 찾은 의도를 추론할 수 있습니다.",
            },
            {
                "qar": "3. 숨은 전제 (저자와 나)",
                "text": "지민이의 마지막 말(\"혼자 빨리 가는 것보다 같이 덜 젖는 쪽이 낫지\") 속에 깔려 있는 생각(전제)은 무엇인가요?",
                "options": [
                    "시간을 조금 더 쓰더라도 친구와 함께 배려하는 것이 더 가치 있다.",
                    "도서관은 비를 피하기에 세상에서 가장 안전한 건물이다.",
                    "비가 올 때는 언제나 집보다 도서관에 가는 규칙을 지켜야 한다.",
                    "우산을 빌려준 사람이 항상 먼저 집에 갈 권리가 있다.",
                ],
                "answer_idx": 0,
                "explanation": "지민이의 판단은 '빠른 개인의 이익보다 함께 덜 힘들게 배려하는 선택이 낫다'는 가치 전제에 기대고 있습니다.",
            },
            {
                "qar": "4. 반론·평가 (내 힘으로)",
                "text": "지민이의 선택에 대해 다른 관점에서 점검해 볼 만한 가장 타당한 질문은 무엇인가요?",
                "options": [
                    "소나기는 원래 여름에만 내리므로 이야기가 틀리지 않았을까?",
                    "만약 지민이나 민수에게 집에 꼭 제시간에 도착해야 하는 급한 약속이 있었다면 기다리는 선택이 최선이었을까?",
                    "우산 색깔이 파란색인지 노란색인지 왜 안 적혀 있을까?",
                    "민수는 왜 아침에 일기예보를 보지 않았는지 혼내야 하지 않을까?",
                ],
                "answer_idx": 1,
                "explanation": "상황의 제약 조건(급한 약속·시간 제한 등)을 들어 선택의 한계와 대안을 검토하는 것이 비판적 평가 질문입니다.",
            },
        ],
    },
    "middle": {
        "label": "중학교 (중1~2)",
        "title": "완벽한 요약 기계의 딜레마",
        "passage": (
            "어느 중학교 도서관에 버튼 하나만 누르면 300쪽짜리 소설을 1분 만에 다섯 줄로 줄여 주는 '요약 기계'가 들어왔다. "
            "처음 한 달 동안 학생들은 짧은 시간에 수십 권의 줄거리를 알게 되었고, 독서 퀴즈 점수도 크게 올랐다. "
            "그러나 두 달째 열린 독서 토론회에서 이상한 일이 벌어졌다. 학생들은 줄거리는 막힘없이 말했지만, "
            "\"주인공이 그 장면에서 왜 망설였을까?\"라는 질문에는 아무도 답하지 못한 것이다. "
            "사서 선생님은 기계를 치우는 대신, '책을 직접 읽고 자기 질문을 세 개 적은 학생만 요약 기계를 복습용으로 쓸 수 있다'는 규칙을 붙였다."
        ),
        "questions": [
            {
                "qar": "1. 사실 확인 (바로 거기에)",
                "text": "사서 선생님이 두 달째 토론회 이후 새로 만든 규칙은 무엇인가요?",
                "options": [
                    "요약 기계를 도서관에서 영구히 철거했다.",
                    "독서 퀴즈 시험을 없애고 요약 기계 사용을 의무화했다.",
                    "책을 직접 읽고 자기 질문 세 개를 적은 학생만 기계를 복습용으로 쓰게 했다.",
                    "요약 기계가 다섯 줄이 아니라 열 줄로 요약하도록 고쳤다.",
                ],
                "answer_idx": 2,
                "explanation": "마지막 문장에 '책을 직접 읽고 자기 질문을 세 개 적은 학생만 요약 기계를 복습용으로 쓸 수 있다'고 명시되어 있습니다.",
            },
            {
                "qar": "2. 추론 (생각하고 찾기)",
                "text": "학생들이 독서 퀴즈 점수는 올랐는데도 토론회에서 주인공의 망설임을 설명하지 못한 까닭으로 가장 타당한 추론은?",
                "options": [
                    "요약 기계가 소설의 결말을 일부러 틀리게 알려 주었기 때문이다.",
                    "줄거리라는 사실 정보만 소비하고, 인물의 감정과 장면의 맥락을 스스로 정독하며 해석하는 과정을 건너뛰었기 때문이다.",
                    "학생들이 토론회 당일에 긴장해서 발표 연습을 못 했기 때문이다.",
                    "300쪽짜리 소설은 중학생이 읽기에 원래 내용이 너무 어렵기 때문이다.",
                ],
                "answer_idx": 1,
                "explanation": "5줄 요약으로 사실 확인 퀴즈는 맞혔지만, 정독과 의미 구성 과정을 생략해 인물 내면 해석에 실패한 맥락을 추론할 수 있습니다.",
            },
            {
                "qar": "3. 숨은 전제 (저자와 나)",
                "text": "사서 선생님이 기계를 아예 없애지 않고 '자기 질문 선행 후 복습용 사용' 규칙을 세운 선택에 깔린 전제는 무엇인가요?",
                "options": [
                    "도구 자체가 나쁜 것이 아니라, 학습자의 능동적 읽기를 먼저 보장할 때 도구가 교육적으로 기능한다.",
                    "요약 기계는 비싼 장비이므로 고장 날 때까지 무조건 계속 사용해야 한다.",
                    "질문을 세 개 이상 적으면 누구나 자동으로 토론을 잘하게 된다.",
                    "독서 퀴즈 점수가 높을수록 비판적 사고력도 반드시 높아진다.",
                ],
                "answer_idx": 0,
                "explanation": "기계 폐기 대신 '직접 읽기·자기 질문 선행'이라는 사용 순서를 설계한 점에서, 도구의 선악보다 활용 순서와 주체성이 핵심이라는 전제를 읽을 수 있습니다.",
            },
            {
                "qar": "4. 반론·평가 (내 힘으로)",
                "text": "사서 선생님의 새 규칙이 실제 학교에서 한계를 겪을 수 있다고 비판한다면, 가장 설득력 있는 반론은 무엇인가요?",
                "options": [
                    "도서관 의자가 부족해져서 학생들이 앉을 자리가 없을 것이다.",
                    "글 읽기가 아주 서툰 학생에게는 300쪽 전체를 먼저 다 읽으라는 조건이 지나친 장벽이 되어, 수준에 맞는 부분 안내가 필요할 수 있다.",
                    "요약 기계의 전기 요금이 도서관 예산을 초과할 것이다.",
                    "소설 대신 만화책만 읽으면 문제가 완전히 해결될 것이다.",
                ],
                "answer_idx": 1,
                "explanation": "독해 기초 수준 학습자에게 일률적 규칙이 장벽이 될 수 있으므로 수준별 비계 조정이 필요하다는 반론이 가장 논리적입니다.",
            },
        ],
    },
    "high": {
        "label": "고등학교 (고1~2)",
        "title": "알고리즘 재판관과 설명할 책임",
        "passage": (
            "한 도시가 보석(석방) 심사 업무의 지연과 인간 판사의 편향을 줄이기 위해 과거 20년 치 판결 데이터를 학습한 AI 보조 시스템을 도입했다. "
            "도입 1년 뒤 심사 처리 속도는 두 배 빨라졌고, 표면적인 재범 예측 정확도도 인간 평균보다 높게 나타났다. "
            "그러나 한 시민단체가 분석해 보니, AI는 과거에 치안 단속이 집중되었던 저소득 거주지 출신 피고인에게 일관되게 높은 위험 점수를 매기고 있었다. "
            "더 큰 문제는 AI가 왜 특정 개인에게 높은 점수를 부여했는지 판사도 개발자도 명확히 설명하지 못한다는 점이었다. "
            "결국 법원은 AI 점수를 최종 결정 근거로 금지하고, 인간 판사가 별도의 반증 자료를 의무적으로 검토하도록 지침을 개정했다."
        ),
        "questions": [
            {
                "qar": "1. 사실 확인 (바로 거기에)",
                "text": "법원이 최종적으로 개정한 지침의 내용으로 옳은 것은?",
                "options": [
                    "AI의 예측 정확도가 높으므로 모든 보석 심사를 AI에 전면 위임했다.",
                    "AI 점수를 최종 결정 근거로 금지하고, 인간 판사가 반증 자료를 의무적으로 검토하게 했다.",
                    "과거 20년 치 데이터 대신 최근 1년 치 데이터만 다시 학습시켰다.",
                    "저소득 거주지 정보를 법원 문서에서 모두 삭제해 비공개로 바꿨다.",
                ],
                "answer_idx": 1,
                "explanation": "마지막 문장에 'AI 점수를 최종 결정 근거로 금지하고, 인간 판사가 별도의 반증 자료를 의무적으로 검토하도록 지침을 개정했다'고 명시되어 있습니다.",
            },
            {
                "qar": "2. 추론 (생각하고 찾기)",
                "text": "지문에서 AI가 높은 평균 정확도를 기록했음에도 저소득 지역 피고인에게 불리한 점수를 매긴 근본 원인은 무엇으로 추론할 수 있나요?",
                "options": [
                    "AI 프로그램 코드에 개발자가 의도적으로 차별 명령을 숨겨 두었기 때문이다.",
                    "과거 20년간의 불균형한 단속·판결 이력이 담긴 학습 데이터의 역사적 편향을 AI가 객관적 패턴으로 학습해 재생산했기 때문이다.",
                    "보석 심사 처리 속도가 두 배 빨라지면서 계산 오류가 발생했기 때문이다.",
                    "시민단체가 전체 표본이 아니라 일부 판결만 임의로 뽑아 분석했기 때문이다.",
                ],
                "answer_idx": 1,
                "explanation": "'과거 20년 치 판결 데이터 학습'과 '과거 치안 단속이 집중되었던 저소득 거주지'를 연결하면 과거 데이터의 구조적 편향이 알고리즘에 내재화되었음을 추론할 수 있습니다.",
            },
            {
                "qar": "3. 숨은 전제 (저자와 나)",
                "text": "법원이 '판사도 개발자도 이유를 설명하지 못한다'는 점을 중대한 문제로 본 데에 깔려 있는 규범적 전제는 무엇인가요?",
                "options": [
                    "공적 판단의 정당성은 통계적 예측 정확도뿐 아니라, 당사자에게 근거를 투명하게 설명하고 반론 기회를 보장하는 절차적 책임에 있다.",
                    "인간 판사는 어떤 경우에도 통계 모델보다 항상 더 높은 예측 정확도를 보인다.",
                    "사법 제도에서는 처리 속도보다 비용 절감이 언제나 최우선 목표다.",
                    "설명할 수 없는 기술은 사법 분야뿐 아니라 모든 산업에서 전면 금지되어야 한다.",
                ],
                "answer_idx": 0,
                "explanation": "높은 평균 정확도에도 최종 근거 사용을 금지한 결정은 '공적 판단에는 설명 가능성과 반증 검토라는 정당화 책임이 필수'라는 전제에 기반합니다.",
            },
            {
                "qar": "4. 반론·평가 (내 힘으로)",
                "text": "법원의 개정 지침(AI 보조 + 인간 판사의 반증 의무 검토)에도 여전히 남을 수 있는 인지적 위험을 가장 예리하게 짚은 평가는?",
                "options": [
                    "AI를 완전히 폐기하지 않으면 인간 판사가 AI가 먼저 제시한 숫자에 무의식적으로 끌리는 '자동화 편향(anchoring)'이 남아 독립 판단이 약화될 수 있다.",
                    "인간 판사가 반증 자료를 검토하면 서류 출력 종이 사용량이 지나치게 늘어날 것이다.",
                    "보석 심사 처리 속도가 느려지면 시민들이 법원을 신뢰하지 않게 될 것이다.",
                    "AI에게 100년 치 데이터를 더 넣으면 모든 편향이 저절로 사라질 것이다.",
                ],
                "answer_idx": 0,
                "explanation": "AI 산출물이 먼저 제시되는 구조에서는 인간이 반증 검토 의무를 지더라도 초기 수치에 의존하는 자동화·기준점 편향이 남을 수 있다는 점이 핵심 비판입니다.",
            },
        ],
    },
}


def score_to_level(score: int) -> str:
    if score <= 1:
        return "basic"
    if score <= 3:
        return "standard"
    return "advanced"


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
