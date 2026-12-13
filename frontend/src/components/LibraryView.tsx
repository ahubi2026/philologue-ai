"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, BookOpen, MessageSquare, PenLine, Plus, Sparkles, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface LibraryViewProps {
  nickname: string;
  selectedGradeId: string | null;
  selectedBookId: string | null;
  onSelectGrade: (gid: string | null) => void;
  onSelectBook: (bid: string | null) => void;
  onOpenQuestion: (bookId: string, qid: string, mode: "write" | "chat" | "reflect") => void;
}

const STAGE_BADGE: Record<string, string> = {
  해석: "bg-blue-100 text-blue-800",
  "근거·추론": "bg-emerald-100 text-emerald-800",
  "반론·평가": "bg-amber-100 text-amber-800",
  "나와 연결하기": "bg-violet-100 text-violet-800",
};

export default function LibraryView({
  nickname,
  selectedGradeId,
  selectedBookId,
  onSelectGrade,
  onSelectBook,
  onOpenQuestion,
}: LibraryViewProps) {
  const [grades, setGrades] = useState<any[]>([]);
  const [bookDetail, setBookDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  // Student QAR self-question state
  const [sqOpen, setSqOpen] = useState(false);
  const [sqType, setSqType] = useState<"inquiry" | "fact">("inquiry");
  const [sqText, setSqText] = useState("");
  const [sqErr, setSqErr] = useState("");
  const [sqSaving, setSqSaving] = useState(false);

  useEffect(() => {
    setLoading(true);
    apiFetch("/api/catalog/grades")
      .then((d) => setGrades(d.grades || []))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedBookId) {
      setBookDetail(null);
      return;
    }
    setLoading(true);
    apiFetch(`/api/catalog/books/${encodeURIComponent(selectedBookId)}`)
      .then((d) => setBookDetail(d))
      .finally(() => setLoading(false));
  }, [selectedBookId]);

  async function refreshBook() {
    if (!selectedBookId) return;
    const d = await apiFetch(`/api/catalog/books/${encodeURIComponent(selectedBookId)}`);
    setBookDetail(d);
  }

  async function handleAddSq(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedBookId) return;
    setSqErr("");
    setSqSaving(true);
    try {
      await apiFetch("/api/student-questions", {
        method: "POST",
        body: JSON.stringify({ book_id: selectedBookId, q_type: sqType, question_text: sqText }),
      });
      setSqText("");
      await refreshBook();
    } catch (err: any) {
      setSqErr(err.message);
    } finally {
      setSqSaving(false);
    }
  }

  async function handleDeleteSq(sqId: number) {
    await apiFetch(`/api/student-questions/${sqId}`, { method: "DELETE" });
    await refreshBook();
  }

  if (loading && !grades.length && !bookDetail) {
    return <div className="p-6 text-sm text-slate-500">도서 목록을 불러오는 중...</div>;
  }

  // 1) 도서 상세 + 학생 QAR 자기 질문(질문지 1·2) + 기본 4단계 문항
  if (selectedBookId && bookDetail) {
    const { book, answered_ids, chatted_ids, reflected_ids, student_questions } = bookDetail;
    const ansSet = new Set<string>(answered_ids || []);
    const chatSet = new Set<string>(chatted_ids || []);
    const refSet = new Set<string>(reflected_ids || []);
    const baseIds = new Set<string>(book.questions.map((q: any) => q.id));
    const baseRefCount = [...refSet].filter((id) => baseIds.has(id)).length;
    const pct = book.questions.length ? Math.round((baseRefCount / book.questions.length) * 100) : 0;

    return (
      <div className="mx-auto max-w-4xl space-y-5">
        <button type="button" onClick={() => onSelectBook(null)} className="btn-secondary text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> 도서 목록으로
        </button>

        <div className="card space-y-2">
          <div className="text-xs font-semibold text-navy-600">
            {book.session}차시 · {book.theme}
          </div>
          <h2 className="text-2xl font-bold text-slate-900">{book.title}</h2>
          <p className="text-sm text-slate-500">
            {[book.author, book.publisher].filter(Boolean).join(" / ")}
          </p>
          <div className="rounded-xl bg-navy-50 px-3.5 py-2.5 text-sm text-navy-800">
            이번 책에서 기를 사고력: <strong>{book.focus}</strong>
          </div>
          <div className="pt-2">
            <div className="mb-1 flex justify-between text-xs text-slate-600">
              <span>
                기본 4단계 진행: 1차 작성 {[...ansSet].filter((x) => baseIds.has(x)).length}/{book.questions.length} · AI 대화{" "}
                {[...chatSet].filter((x) => baseIds.has(x)).length}/{book.questions.length} · 성찰 완료 {baseRefCount}/
                {book.questions.length}
              </span>
              <span className="font-bold text-navy-700">{pct}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
              <div className="h-full bg-navy-600 transition-all" style={{ width: `${pct}%` }} />
            </div>
          </div>
        </div>

        {/* 손혜숙(2024) 학생 자기 질문 생성 (QAR 질문지 1·2) */}
        <div className="card border-indigo-200 bg-indigo-50/40">
          <button
            type="button"
            onClick={() => setSqOpen(!sqOpen)}
            className="flex w-full items-center justify-between text-left"
          >
            <div>
              <h3 className="flex items-center gap-2 text-base font-bold text-indigo-900">
                <Sparkles className="h-4 w-4" /> 내가 만든 질문 (QAR 질문지 1·2 — 나만의 질문으로 AI 대화하기)
              </h3>
              <p className="mt-0.5 text-xs text-indigo-700">
                등록한 질문 {student_questions?.length || 0}개 · 질문지 2(쟁점 질문)는 바로 AI 소크라테스 탐구를 할 수 있어요!
              </p>
            </div>
            <span className="text-xs font-bold text-indigo-700">{sqOpen ? "접기 ▲" : "열기 ▼"}</span>
          </button>

          {sqOpen && (
            <div className="mt-4 space-y-4 border-t border-indigo-200/70 pt-4">
              {sqErr && <div className="rounded-xl bg-rose-50 p-2.5 text-xs text-rose-700">{sqErr}</div>}
              <form onSubmit={handleAddSq} className="space-y-3">
                <div className="flex flex-wrap gap-3 text-xs">
                  <label className="flex cursor-pointer items-center gap-1.5 font-semibold text-slate-800">
                    <input
                      type="radio"
                      checked={sqType === "inquiry"}
                      onChange={() => setSqType("inquiry")}
                    />
                    🔥 질문지 2: 생각해 볼 쟁점 질문 (AI 탐구 가능)
                  </label>
                  <label className="flex cursor-pointer items-center gap-1.5 font-semibold text-slate-800">
                    <input type="radio" checked={sqType === "fact"} onChange={() => setSqType("fact")} />
                    📘 질문지 1: 어휘·내용 확인 메모
                  </label>
                </div>
                <textarea
                  rows={2}
                  value={sqText}
                  onChange={(e) => setSqText(e.target.value)}
                  placeholder="예: 주인공이 끝까지 비밀을 지킨 선택은 정말 친구를 위한 것이었을까?"
                  className="input-base"
                />
                <button type="submit" disabled={sqSaving} className="btn-primary text-xs">
                  <Plus className="h-3.5 w-3.5" /> {sqSaving ? "등록 중..." : "내 질문 등록하기"}
                </button>
              </form>

              {student_questions?.length > 0 && (
                <div className="space-y-2.5">
                  {student_questions.map((sq: any) => {
                    const qid = `sq-${sq.id}`;
                    const isInq = sq.q_type === "inquiry";
                    const done = ansSet.has(qid);
                    const chat = chatSet.has(qid);
                    const ref = refSet.has(qid);
                    return (
                      <div key={sq.id} className="rounded-xl border border-indigo-200 bg-white p-3.5">
                        <div className="mb-1 flex flex-wrap items-center gap-2 text-xs">
                          <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 font-bold text-indigo-800">
                            {isInq ? "🔥 질문지 2 (쟁점)" : "📘 질문지 1 (어휘·사실)"}
                          </span>
                          {done && <span className="text-emerald-700 font-semibold">✅ 1차</span>}
                          {chat && <span className="text-blue-700 font-semibold">💬 대화</span>}
                          {ref && <span className="text-violet-700 font-semibold">📝 성찰</span>}
                        </div>
                        <p className="mb-2.5 text-sm font-medium text-slate-900">{sq.question_text}</p>
                        <div className="flex flex-wrap gap-2">
                          {isInq && (
                            <>
                              <button
                                type="button"
                                onClick={() => onOpenQuestion(book.id, qid, "write")}
                                className="btn-secondary py-1.5 text-xs"
                              >
                                <PenLine className="h-3.5 w-3.5" /> 내 생각
                              </button>
                              <button
                                type="button"
                                disabled={!done}
                                onClick={() => onOpenQuestion(book.id, qid, "chat")}
                                className="btn-secondary py-1.5 text-xs"
                              >
                                <MessageSquare className="h-3.5 w-3.5" /> AI 대화
                              </button>
                              <button
                                type="button"
                                disabled={!chat}
                                onClick={() => onOpenQuestion(book.id, qid, "reflect")}
                                className="btn-secondary py-1.5 text-xs"
                              >
                                성찰일지
                              </button>
                            </>
                          )}
                          {!done && (
                            <button
                              type="button"
                              onClick={() => handleDeleteSq(sq.id)}
                              className="inline-flex items-center gap-1 rounded-xl border border-rose-200 px-2.5 py-1.5 text-xs text-rose-600 hover:bg-rose-50"
                            >
                              <Trash2 className="h-3.5 w-3.5" /> 삭제
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>

        {/* 기본 4단계 문항 */}
        <div className="space-y-3">
          <h3 className="text-lg font-bold text-slate-900">🤔 생각해볼 문제 (기본 4단계)</h3>
          {book.questions.map((q: any, idx: number) => {
            const done = ansSet.has(q.id);
            const chat = chatSet.has(q.id);
            const ref = refSet.has(q.id);
            return (
              <div key={q.id} className="card space-y-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className={`rounded-full px-2.5 py-0.5 font-bold ${STAGE_BADGE[q.stage] || "bg-slate-100"}`}>
                    {idx + 1}. {q.stage}
                  </span>
                  {done && <span className="font-semibold text-emerald-700">✅ 1차 작성</span>}
                  {chat && <span className="font-semibold text-blue-700">💬 AI 대화</span>}
                  {ref && <span className="font-semibold text-violet-700">📝 성찰 완료</span>}
                </div>
                <p className="text-base font-semibold text-slate-900 leading-relaxed">{q.text}</p>
                <div className="grid gap-2 sm:grid-cols-3">
                  <button
                    type="button"
                    onClick={() => onOpenQuestion(book.id, q.id, "write")}
                    className="btn-secondary text-xs"
                  >
                    ✏️ {done ? "1차 생각 보기/수정" : "내 생각 쓰기"}
                  </button>
                  <button
                    type="button"
                    disabled={!done}
                    onClick={() => onOpenQuestion(book.id, q.id, "chat")}
                    className="btn-primary text-xs"
                  >
                    🤖 {chat ? "AI 대화 이어하기" : "소크라테스 AI 대화"}
                  </button>
                  <button
                    type="button"
                    disabled={!chat}
                    onClick={() => onOpenQuestion(book.id, q.id, "reflect")}
                    className="btn-secondary text-xs"
                  >
                    📝 {ref ? "성찰일지 보기" : "성찰일지 쓰기"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  // 2) 특정 학년의 도서 목록
  if (selectedGradeId) {
    const grade = grades.find((g) => g.id === selectedGradeId);
    if (!grade) return null;
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <button type="button" onClick={() => onSelectGrade(null)} className="btn-secondary text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> 학년 선택으로
        </button>
        <div>
          <h2 className="text-2xl font-bold text-navy-800">📖 {grade.name} 도서 ({grade.books.length}권)</h2>
          <p className="text-sm text-slate-500">읽은 책을 선택하면 자기 질문과 4단계 소크라테스 문제가 나옵니다.</p>
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {grade.books.map((b: any) => (
            <div key={b.id} className="card flex flex-col justify-between gap-3 hover:border-navy-600 transition">
              <div>
                <div className="text-xs font-semibold text-navy-600">
                  {b.session}차시 · {b.theme}
                </div>
                <h3 className="mt-1 text-lg font-bold text-slate-900">{b.title}</h3>
                <p className="text-xs text-slate-500">{[b.author, b.publisher].filter(Boolean).join(" / ")}</p>
                <p className="mt-2 text-xs text-slate-600">중점 사고력: {b.focus}</p>
              </div>
              <button type="button" onClick={() => onSelectBook(b.id)} className="btn-primary w-full text-xs">
                <BookOpen className="h-3.5 w-3.5" /> 이 책으로 탐구하기 →
              </button>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // 3) 학년 선택 화면
  const grouped: Record<string, any[]> = {};
  for (const g of grades) {
    const lv = g.school_level || "middle";
    grouped[lv] = grouped[lv] || [];
    grouped[lv].push(g);
  }
  const order = ["elementary", "middle", "high"].filter((k) => grouped[k]?.length);
  const labels: Record<string, string> = { elementary: "초등학교", middle: "중학교", high: "고등학교" };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-navy-800">📚 학년을 선택하세요</h2>
        <p className="mt-1 text-sm text-slate-600">{nickname} 님, 오늘은 어떤 책을 읽고 함께 생각해 볼까요?</p>
      </div>
      {order.map((lv) => (
        <div key={lv} className="space-y-3">
          <h3 className="text-base font-bold text-slate-700">{labels[lv] || lv}</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            {grouped[lv].map((g) => (
              <button
                key={g.id}
                type="button"
                onClick={() => onSelectGrade(g.id)}
                className="card flex items-center justify-between text-left transition hover:border-navy-600 hover:bg-navy-50/40"
              >
                <div>
                  <div className="text-lg font-bold text-navy-800">{g.name}</div>
                  <div className="text-xs text-slate-500">권장 도서 {g.books.length}권</div>
                </div>
                <span className="rounded-xl bg-navy-100 px-3 py-1.5 text-xs font-bold text-navy-700">열기 →</span>
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
