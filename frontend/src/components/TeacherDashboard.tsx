"use client";

import { useEffect, useState } from "react";
import { Download, Sparkles } from "lucide-react";
import { apiFetch, downloadCsv } from "@/lib/api";

interface TeacherDashboardProps {
  readingLevels: Record<string, string>;
  providers: Record<string, any>;
  dbStatus: string;
}

const TABS = [
  { id: "students", label: "👥 학생·수준·통제" },
  { id: "process", label: "🔍 사고 과정 열람" },
  { id: "compare", label: "📈 비교·통계 분석" },
  { id: "audit", label: "📌 메타 비평·토론" },
  { id: "cms", label: "📚 도서·문항 CMS" },
  { id: "export", label: "📊 연구용 CSV (7종)" },
] as const;

export default function TeacherDashboard({ readingLevels, providers, dbStatus }: TeacherDashboardProps) {
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("students");
  const [overview, setOverview] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  // Tab 1: Level & Research control
  const [selStuId, setSelStuId] = useState<number | null>(null);
  const [selLevel, setSelLevel] = useState("standard");
  const [lockMode, setLockMode] = useState(false);
  const [lockedProv, setLockedProv] = useState("gemini");
  const [adaptCap, setAdaptCap] = useState(true);
  const [promptVer, setPromptVer] = useState("v2.0-socratic");

  // Tab 2: Student Process
  const [procStuId, setProcStuId] = useState<number | null>(null);
  const [procQs, setProcQs] = useState<any[]>([]);
  const [procQid, setProcQid] = useState<string>("");
  const [procDetail, setProcDetail] = useState<any>(null);

  // Tab 3: Comparison
  const [compRecords, setCompRecords] = useState<any[]>([]);

  // Tab 4: Audit
  const [audit, setAudit] = useState<any>(null);

  // Tab 5: CMS
  const [cmsData, setCmsData] = useState<any>(null);
  const [cmsGradeId, setCmsGradeId] = useState("e5");
  const [cmsTitle, setCmsTitle] = useState("");
  const [cmsAuthor, setCmsAuthor] = useState("");
  const [cmsTheme, setCmsTheme] = useState("");
  const [cmsFocus, setCmsFocus] = useState("");
  const [cmsCtx, setCmsCtx] = useState("");
  const [cmsQs, setCmsQs] = useState(["", "", "", ""]);
  const [drafting, setDrafting] = useState(false);

  // Tab 6: Export
  const [maskPii, setMaskPii] = useState(true);

  async function loadOverview() {
    const d = await apiFetch("/api/teacher/overview");
    setOverview(d);
    if (d.students?.length && selStuId === null) {
      setSelStuId(d.students[0].id);
      setSelLevel(d.students[0].reading_level);
      setProcStuId(d.students[0].id);
    }
    const c = d.research_control;
    if (c) {
      setLockMode(Boolean(c.research_lock_mode));
      setLockedProv(c.locked_provider || "gemini");
      setAdaptCap(Boolean(c.adaptive_turn_cap));
      setPromptVer(c.prompt_version || "v2.0-socratic");
    }
  }

  useEffect(() => {
    loadOverview();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    setMsg("");
    setErr("");
    if (tab === "compare") {
      apiFetch("/api/teacher/comparison").then((d) => setCompRecords(d.records || []));
    } else if (tab === "audit") {
      apiFetch("/api/teacher/audit").then(setAudit);
    } else if (tab === "cms") {
      apiFetch("/api/teacher/cms/books").then(setCmsData);
    }
  }, [tab]);

  useEffect(() => {
    if (tab !== "process" || !procStuId) return;
    apiFetch(`/api/teacher/students/${procStuId}/questions`).then((d) => {
      const list = d.questions || [];
      setProcQs(list);
      if (list.length) setProcQid(list[0].question_id);
      else {
        setProcQid("");
        setProcDetail(null);
      }
    });
  }, [tab, procStuId]);

  useEffect(() => {
    if (tab !== "process" || !procStuId || !procQid) return;
    apiFetch(`/api/teacher/students/${procStuId}/questions/${encodeURIComponent(procQid)}`).then(setProcDetail);
  }, [tab, procStuId, procQid]);

  async function handleSaveLevel() {
    if (!selStuId) return;
    await apiFetch(`/api/teacher/students/${selStuId}/level`, {
      method: "PUT",
      body: JSON.stringify({ reading_level: selLevel }),
    });
    setMsg("학생 독해 수준이 저장되었습니다.");
    await loadOverview();
  }

  async function handleSaveControl(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/api/teacher/research-control", {
      method: "PUT",
      body: JSON.stringify({
        research_lock_mode: lockMode,
        locked_provider: lockedProv,
        adaptive_turn_cap: adaptCap,
        prompt_version: promptVer,
      }),
    });
    setMsg("연구·수업 통제 설정이 저장되었습니다.");
    await loadOverview();
  }

  async function handleDraftQuestions() {
    if (!cmsTitle.trim()) {
      setErr("도서명을 먼저 입력해 주세요.");
      return;
    }
    setErr("");
    setDrafting(true);
    try {
      const gradeObj = (cmsData?.grades || []).find((g: any) => g.id === cmsGradeId);
      const res = await apiFetch("/api/teacher/cms/draft-questions", {
        method: "POST",
        body: JSON.stringify({
          grade_name: gradeObj?.name || cmsGradeId,
          title: cmsTitle,
          author: cmsAuthor,
          theme: cmsTheme,
          focus: cmsFocus,
          context_for_ai: cmsCtx,
        }),
      });
      setCmsQs(res.drafts || ["", "", "", ""]);
      setMsg(`AI(${res.model})가 4단계 질문 초안을 생성했습니다. 검토 후 저장해 주세요.`);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setDrafting(false);
    }
  }

  async function handleAddBook(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setMsg("");
    const stages = cmsData?.stages_order || ["해석", "근거·추론", "반론·평가", "나와 연결하기"];
    try {
      const res = await apiFetch("/api/teacher/cms/books", {
        method: "POST",
        body: JSON.stringify({
          grade_id: cmsGradeId,
          session: 0,
          theme: cmsTheme || "자유 주제",
          title: cmsTitle,
          author: cmsAuthor,
          focus: cmsFocus || "비판적 사고",
          context_for_ai: cmsCtx,
          is_active: true,
          questions: stages.map((st: string, i: number) => ({ stage: st, text: cmsQs[i] })),
        }),
      });
      setMsg(`새 도서(${res.book_id})와 4단계 문항이 저장되었습니다!`);
      setCmsTitle("");
      setCmsAuthor("");
      setCmsTheme("");
      setCmsFocus("");
      setCmsCtx("");
      setCmsQs(["", "", "", ""]);
      setCmsData(await apiFetch("/api/teacher/cms/books"));
    } catch (e: any) {
      setErr(e.message);
    }
  }

  if (!overview) return <div className="p-6 text-sm text-slate-500">교사 대시보드를 불러오는 중...</div>;

  const { kpis, students } = overview;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-navy-800">👩‍🏫 교사·연구자 대시보드</h2>
        <p className="text-xs text-slate-500">저장소: {dbStatus} · 필로로그 AI v2.0 (FastAPI + Next.js)</p>
      </div>

      {/* KPI 카드 */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="card p-4">
          <div className="text-xs text-slate-500">참여 학생</div>
          <div className="mt-1 text-2xl font-bold text-navy-800">{kpis.student_count}명</div>
        </div>
        <div className="card p-4">
          <div className="text-xs text-slate-500">1차 작성 문항</div>
          <div className="mt-1 text-2xl font-bold text-navy-800">{kpis.total_answers}건</div>
        </div>
        <div className="card p-4">
          <div className="text-xs text-slate-500">AI 대화 턴</div>
          <div className="mt-1 text-2xl font-bold text-navy-800">{kpis.total_turns}턴</div>
        </div>
        <div className="card p-4">
          <div className="text-xs text-slate-500">성찰 완료 / 메타 비평</div>
          <div className="mt-1 text-2xl font-bold text-navy-800">
            {kpis.total_reflections} / {kpis.total_flagged}
          </div>
        </div>
      </div>

      {/* 지연 로딩 탭 바 */}
      <div className="flex flex-wrap gap-1.5 rounded-2xl border border-slate-200 bg-white p-1.5">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
              tab === t.id ? "bg-navy-700 text-white shadow-sm" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {msg && <div className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{msg}</div>}
      {err && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{err}</div>}

      {/* 탭 1: 학생·수준·연구 통제 */}
      {tab === "students" && (
        <div className="space-y-5">
          <div className="card overflow-x-auto">
            <h3 className="mb-3 text-base font-bold text-navy-800">참여 학생 현황</h3>
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-slate-600">
                <tr>
                  <th className="p-2">익명번호</th>
                  <th className="p-2">별명 (아이디)</th>
                  <th className="p-2">독해 수준</th>
                  <th className="p-2">진단 점수</th>
                  <th className="p-2">1차</th>
                  <th className="p-2">대화 턴</th>
                  <th className="p-2">성찰</th>
                  <th className="p-2">메타 비평</th>
                </tr>
              </thead>
              <tbody>
                {students.map((s: any) => (
                  <tr key={s.id} className="border-b last:border-0">
                    <td className="p-2 font-bold text-navy-700">{s.anon_id}</td>
                    <td className="p-2">
                      {s.nickname} <span className="text-slate-400">({s.username})</span>
                    </td>
                    <td className="p-2">{readingLevels[s.reading_level] || s.reading_level}</td>
                    <td className="p-2">
                      {s.diagnostic
                        ? `${s.diagnostic.phase === "pre" ? "사전" : "사후"} ${s.diagnostic.score}/${s.diagnostic.max_score}`
                        : "미응시"}
                    </td>
                    <td className="p-2">{s.answered_q}</td>
                    <td className="p-2">{s.user_turns}</td>
                    <td className="p-2">{s.reflected_q}</td>
                    <td className="p-2">{s.flagged_cnt}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="card space-y-3">
              <h3 className="text-base font-bold text-navy-800">독해 수준(비계 난이도) 조정</h3>
              <select
                value={selStuId ?? ""}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelStuId(id);
                  const found = students.find((x: any) => x.id === id);
                  if (found) setSelLevel(found.reading_level);
                }}
                className="input-base"
              >
                {students.map((s: any) => (
                  <option key={s.id} value={s.id}>
                    {s.anon_id} · {s.nickname} ({s.username})
                  </option>
                ))}
              </select>
              <select value={selLevel} onChange={(e) => setSelLevel(e.target.value)} className="input-base">
                {Object.entries(readingLevels).map(([k, lb]) => (
                  <option key={k} value={k}>
                    {lb} ({k})
                  </option>
                ))}
              </select>
              <button type="button" onClick={handleSaveLevel} className="btn-primary w-full">
                수준 저장
              </button>
            </div>

            <form onSubmit={handleSaveControl} className="card space-y-3">
              <h3 className="text-base font-bold text-navy-800">🧪 연구·수업 통제 모드 (Etkin 2025 · Li 2025)</h3>
              <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold">
                <input type="checkbox" checked={lockMode} onChange={(e) => setLockMode(e.target.checked)} />
                <span>🔒 연구·수업 통제 모드 ON (학생 독해 수준·AI 엔진 변경 잠금)</span>
              </label>
              <select value={lockedProv} onChange={(e) => setLockedProv(e.target.value)} className="input-base">
                {Object.entries(providers).map(([k, v]: any) => (
                  <option key={k} value={k}>
                    고정 AI 엔진: {v.label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={promptVer}
                onChange={(e) => setPromptVer(e.target.value)}
                placeholder="프롬프트 버전 태그 (예: v2.0-socratic)"
                className="input-base"
              />
              <label className="flex cursor-pointer items-center gap-2 text-xs">
                <input type="checkbox" checked={adaptCap} onChange={(e) => setAdaptCap(e.target.checked)} />
                <span>⚖️ 수준별 최대 AI 턴 차별화 (기초 8 · 표준 6 · 심화 4턴)</span>
              </label>
              <button type="submit" className="btn-primary w-full">
                통제 설정 저장 💾
              </button>
            </form>
          </div>
        </div>
      )}

      {/* 탭 2: 학생 사고 과정 열람 */}
      {tab === "process" && (
        <div className="space-y-4">
          <div className="card grid gap-3 sm:grid-cols-2">
            <select
              value={procStuId ?? ""}
              onChange={(e) => setProcStuId(Number(e.target.value))}
              className="input-base"
            >
              {students.map((s: any) => (
                <option key={s.id} value={s.id}>
                  {s.anon_id} · {s.nickname} ({s.username})
                </option>
              ))}
            </select>
            <select value={procQid} onChange={(e) => setProcQid(e.target.value)} className="input-base">
              {procQs.map((q: any) => (
                <option key={q.question_id} value={q.question_id}>
                  {q.label}
                </option>
              ))}
            </select>
          </div>

          {procDetail && (
            <div className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="card space-y-2">
                  <div className="text-sm font-bold text-navy-800">✏️ 1차 해석 (원본)</div>
                  {procDetail.answers?.length ? (
                    (() => {
                      const a = procDetail.answers.find((x: any) => x.is_baseline) || procDetail.answers[procDetail.answers.length - 1];
                      return (
                        <div className="space-y-2 text-sm">
                          {a.is_baseline ? <span className="text-xs font-bold text-amber-700">🔒 원본 기준선 잠금됨</span> : null}
                          {a.evidence_quote && <div className="rounded-lg bg-slate-50 p-2 text-xs">📖 근거: {a.evidence_quote}</div>}
                          <p className="whitespace-pre-wrap text-slate-800">{a.answer}</p>
                        </div>
                      );
                    })()
                  ) : (
                    <p className="text-xs text-slate-400">기록 없음</p>
                  )}
                </div>

                <div className="card space-y-2">
                  <div className="text-sm font-bold text-emerald-800">📝 최종 판단 및 성찰일지</div>
                  {procDetail.reflections?.length ? (
                    (() => {
                      const r = procDetail.reflections[procDetail.reflections.length - 1];
                      return (
                        <div className="space-y-2 text-sm">
                          <div className="text-xs font-bold text-emerald-700">생각 변화: {r.changed_mind}</div>
                          <p className="whitespace-pre-wrap text-slate-800">{r.content}</p>
                          {r.discussion_question && (
                            <div className="rounded-lg bg-emerald-50 p-2 text-xs font-semibold text-emerald-900">
                              💬 토론 질문: {r.discussion_question}
                            </div>
                          )}
                        </div>
                      );
                    })()
                  ) : (
                    <p className="text-xs text-slate-400">미작성</p>
                  )}
                </div>
              </div>

              <div className="card space-y-2">
                <div className="text-sm font-bold text-navy-800">💬 소크라테스 AI 대화 전문 ({procDetail.chats?.length || 0}건)</div>
                {(procDetail.chats || []).map((c: any) => (
                  <div key={c.id} className="rounded-xl bg-slate-50 p-3 text-xs">
                    <div className="font-bold text-slate-600">
                      {c.role === "assistant" ? "🤖 AI" : "🧑‍🎓 학생"} · {c.turn_no}턴
                      {c.flagged_error ? ` 📌[${c.error_type || "오류"}] ${c.error_note || ""}` : ""}
                    </div>
                    <p className="mt-1 whitespace-pre-wrap text-slate-800">{c.content}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 탭 3: 비교·통계 분석 */}
      {tab === "compare" && (
        <div className="card space-y-3 overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-bold text-navy-800">학생별 전후 활동량·변화 비교 ({compRecords.length}건)</h3>
            <span className="text-xs text-slate-500">
              ※ 글자 수·턴 수는 활동량 참고 지표이며, 비판적 사고 평가는 별도 루브릭 채점을 병행합니다.
            </span>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-slate-50 text-slate-600">
              <tr>
                <th className="p-2">익명</th>
                <th className="p-2">수준</th>
                <th className="p-2">도서</th>
                <th className="p-2">사고 단계</th>
                <th className="p-2">1차(자)</th>
                <th className="p-2">최종(자)</th>
                <th className="p-2">턴</th>
                <th className="p-2">변화</th>
              </tr>
            </thead>
            <tbody>
              {compRecords.slice(0, 80).map((r, i) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="p-2 font-bold">{r.anon_id}</td>
                  <td className="p-2">{readingLevels[r.reading_level] || r.reading_level}</td>
                  <td className="p-2">{r.book_title}</td>
                  <td className="p-2">{r.stage}</td>
                  <td className="p-2">{r.answer_len}</td>
                  <td className="p-2 font-bold text-navy-700">{r.final_len}</td>
                  <td className="p-2">{r.user_turns}</td>
                  <td className="p-2">{r.changed_mind || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* 탭 4: 메타 비평 · 토론 질문 */}
      {tab === "audit" && audit && (
        <div className="space-y-4">
          <div className="card space-y-3">
            <h3 className="text-base font-bold text-navy-800">
              📌 학생 메타 독자 AI 비평 로그 ({audit.flagged?.length || 0}건)
            </h3>
            {Object.keys(audit.type_counts || {}).length > 0 && (
              <div className="flex flex-wrap gap-2">
                {Object.entries(audit.type_counts).map(([k, v]: any) => (
                  <span key={k} className="rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-900">
                    {k}: {v}건
                  </span>
                ))}
              </div>
            )}
            {(audit.flagged || []).map((f: any) => (
              <div key={f.id} className="rounded-xl border border-slate-200 p-3 text-xs space-y-1">
                <div className="font-bold text-navy-700">
                  {f.anon_id} ({f.nickname}) · [{f.error_type_label}] · {f.question_label}
                </div>
                <p className="text-slate-800">{f.content}</p>
                {f.error_note && (
                  <div className="rounded-lg bg-amber-50 p-2 text-amber-900">🧑‍🎓 학생 근거: {f.error_note}</div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 탭 5: 교사 도서·문항 CMS */}
      {tab === "cms" && (
        <form onSubmit={handleAddBook} className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-bold text-navy-800">➕ 새 도서 · 4단계 소크라테스 문항 등록 (CMS)</h3>
            <button
              type="button"
              disabled={drafting}
              onClick={handleDraftQuestions}
              className="btn-secondary text-xs"
            >
              <Sparkles className="h-3.5 w-3.5" /> {drafting ? "AI 초안 생성 중..." : "AI로 4단계 질문 초안 만들기"}
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <select value={cmsGradeId} onChange={(e) => setCmsGradeId(e.target.value)} className="input-base">
              {(cmsData?.grades || []).map((g: any) => (
                <option key={g.id} value={g.id}>
                  {g.name} ({g.books.length}권)
                </option>
              ))}
            </select>
            <input
              type="text"
              required
              value={cmsTitle}
              onChange={(e) => setCmsTitle(e.target.value)}
              placeholder="도서명 (필수)"
              className="input-base"
            />
            <input
              type="text"
              value={cmsAuthor}
              onChange={(e) => setCmsAuthor(e.target.value)}
              placeholder="저자"
              className="input-base"
            />
            <input
              type="text"
              value={cmsTheme}
              onChange={(e) => setCmsTheme(e.target.value)}
              placeholder="핵심 주제 (예: 연대와 정의)"
              className="input-base"
            />
          </div>
          <input
            type="text"
            value={cmsFocus}
            onChange={(e) => setCmsFocus(e.target.value)}
            placeholder="중점 사고력 (예: 비판적·배려적 사고)"
            className="input-base"
          />
          <textarea
            rows={2}
            value={cmsCtx}
            onChange={(e) => setCmsCtx(e.target.value)}
            placeholder="AI에게 전달할 도서 핵심 맥락 (교사 검증 줄거리·쟁점)"
            className="input-base"
          />
          <div className="space-y-2.5">
            {["1. 해석", "2. 근거·추론", "3. 반론·평가", "4. 나와 연결하기"].map((lb, i) => (
              <div key={lb}>
                <label className="mb-1 block text-xs font-bold text-navy-700">{lb}</label>
                <textarea
                  rows={2}
                  required
                  value={cmsQs[i]}
                  onChange={(e) =>
                    setCmsQs((prev) => prev.map((v, idx) => (idx === i ? e.target.value : v)))
                  }
                  className="input-base"
                />
              </div>
            ))}
          </div>
          <button type="submit" className="btn-primary w-full py-3">
            💾 새 도서·문항 저장하기
          </button>
        </form>
      )}

      {/* 탭 6: 연구용 익명 CSV 7종 */}
      {tab === "export" && (
        <div className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-bold text-navy-800">📊 연구 분석용 익명 CSV 내보내기 (7종)</h3>
            <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-navy-800">
              <input type="checkbox" checked={maskPii} onChange={(e) => setMaskPii(e.target.checked)} />
              <span>🔒 자유서술 개인정보(PII) 일괄 자동 마스킹</span>
            </label>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {[
              ["answers", "1) 1차 해석 (원문 근거·원본 잠금 포함)"],
              ["chat_logs", "2) AI 대화 로그 (메타 비평·프롬프트 버전 포함)"],
              ["reflections", "3) 최종 판단·성찰일지·토론 질문"],
              ["coding_pairs", "4) 질적 코딩 작업지 (Q·E 코딩 시트)"],
              ["diagnostics", "5) 사전·사후 QAR 독해 진단 결과"],
              ["student_questions", "6) 학생 자기 질문 (QAR 질문지 1·2)"],
              ["community_comments", "7) 학급 탐구공동체 댓글·상호작용"],
            ].map(([key, label]) => (
              <div key={key} className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5">
                <span className="text-xs font-semibold text-slate-800">{label}</span>
                <button
                  type="button"
                  onClick={() => downloadCsv(key, maskPii)}
                  className="btn-secondary shrink-0 py-1.5 text-xs"
                >
                  <Download className="h-3.5 w-3.5" /> CSV
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
