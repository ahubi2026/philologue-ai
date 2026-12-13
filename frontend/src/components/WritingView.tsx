"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, Lock, Save } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface WritingViewProps {
  questionId: string;
  onBackBook: () => void;
  onGoChat: (questionId: string) => void;
  onGoQuestion: (questionId: string) => void;
}

export default function WritingView({ questionId, onBackBook, onGoChat, onGoQuestion }: WritingViewProps) {
  const [data, setData] = useState<any>(null);
  const [evidence, setEvidence] = useState("");
  const [answer, setAnswer] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    setError("");
    setSuccess("");
    apiFetch(`/api/answers/${encodeURIComponent(questionId)}`).then((d) => {
      setData(d);
      const src = d.baseline || d.latest;
      setEvidence(src?.evidence_quote || "");
      setAnswer(src?.answer || "");
    });
  }, [questionId]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!data) return;
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const res = await apiFetch("/api/answers", {
        method: "POST",
        body: JSON.stringify({
          book_id: data.book.id,
          question_id: data.question.id,
          evidence_quote: evidence,
          answer,
        }),
      });
      setData((prev: any) => ({ ...prev, latest: res.latest }));
      setSuccess("원문 근거와 1차 생각이 저장되었습니다! 이제 소크라테스 AI와 대화할 수 있어요.");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (!data) return <div className="p-6 text-sm text-slate-500">문항을 불러오는 중...</div>;

  const { book, question, is_locked, latest, baseline, min_answer_len } = data;
  const ids = book.questions.map((x: any) => x.id);
  const idx = ids.indexOf(question.id);
  const nextQid = idx >= 0 && idx + 1 < ids.length ? ids[idx + 1] : null;
  const shown = baseline || latest;

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <button type="button" onClick={onBackBook} className="btn-secondary text-xs">
        <ArrowLeft className="h-3.5 w-3.5" /> 생각해볼 문제로
      </button>

      <div className="space-y-1">
        <div className="text-xs font-semibold text-navy-600">
          {book.title} · {question.stage}
        </div>
        <h2 className="text-xl font-bold text-slate-900 leading-snug">{question.text}</h2>
      </div>

      {is_locked ? (
        <div className="card space-y-4 border-amber-200 bg-amber-50/40">
          <div className="flex items-start gap-2.5 text-sm text-amber-900">
            <Lock className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <strong>1차 해석 원본이 잠겨 있습니다.</strong> AI 대화를 시작한 뒤에는 사전-사후 비교를 위해 처음 생각을
              보존합니다. 생각이 달라진 점은 <strong>성찰일지(최종 판단)</strong>에 기록해 주세요.
            </div>
          </div>
          {shown && (
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
              {shown.evidence_quote && (
                <div>
                  <div className="text-xs font-bold text-navy-700">📖 내가 찾은 원문 근거 (장면·쪽수·문장)</div>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{shown.evidence_quote}</p>
                </div>
              )}
              <div className="border-t pt-3">
                <div className="text-xs font-bold text-navy-700">✏️ 나의 1차 해석 (원본)</div>
                <p className="mt-1 whitespace-pre-wrap text-sm text-slate-900">{shown.answer}</p>
              </div>
              <div className="text-xs text-slate-400">원본 저장: {String(shown.created_at).replace("T", " ")}</div>
            </div>
          )}
        </div>
      ) : (
        <form onSubmit={handleSave} className="card space-y-4">
          <p className="text-sm text-slate-600">
            AI와 대화하기 전에 <strong>먼저 책을 읽고 원문 근거와 내 생각</strong>을 적어 보세요. 대화를 시작하면 처음
            생각은 <strong>비교용 원본으로 안전하게 잠금</strong> 보관됩니다.
          </p>
          {error && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
          {success && <div className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700">{success}</div>}

          <div>
            <label className="mb-1.5 flex items-center justify-between text-xs font-bold text-slate-700">
              <span>📖 근거가 된 책의 장면·쪽수 또는 인상 깊은 문장 (최소 10자)</span>
              <span className="text-slate-400">{evidence.trim().length}자</span>
            </label>
            <textarea
              rows={3}
              value={evidence}
              onChange={(e) => setEvidence(e.target.value)}
              placeholder='예: 3장(○○쪽)에서 주인공이 친구를 위해 끝까지 남기로 결심하며 "..."라고 말한 장면'
              className="input-base"
            />
          </div>

          <div>
            <label className="mb-1.5 flex items-center justify-between text-xs font-bold text-slate-700">
              <span>✏️ 내 생각 — 1차 해석 (최소 {min_answer_len}자)</span>
              <span className="text-slate-400">{answer.trim().length}자</span>
            </label>
            <textarea
              rows={6}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="나는 ~라고 생각한다. 왜냐하면 책의 위 장면에서 ~하기 때문이다."
              className="input-base"
            />
          </div>

          <button type="submit" disabled={saving} className="btn-secondary w-full py-2.5 font-semibold">
            <Save className="h-4 w-4" /> {saving ? "저장 중..." : "원문 근거와 1차 생각 저장하기"}
          </button>
        </form>
      )}

      <div className="flex flex-col gap-2 sm:flex-row">
        <button
          type="button"
          disabled={!latest}
          onClick={() => onGoChat(question.id)}
          className="btn-primary flex-1 py-3"
        >
          🤖 소크라테스 AI와 대화하기 →
        </button>
        {nextQid && (
          <button type="button" onClick={() => onGoQuestion(nextQid)} className="btn-secondary py-3">
            다음 문제로 →
          </button>
        )}
      </div>
    </div>
  );
}
