"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, BookOpen, Save, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface ReflectionViewProps {
  questionId: string;
  changeTypeLabels: Record<string, string>;
  onBackChat: (questionId: string) => void;
  onBackBook: () => void;
  onGoCommunity: (bookId: string) => void;
}

export default function ReflectionView({
  questionId,
  changeTypeLabels,
  onBackChat,
  onBackBook,
  onGoCommunity,
}: ReflectionViewProps) {
  const [data, setData] = useState<any>(null);
  const [changedMind, setChangedMind] = useState("수정");
  const [content, setContent] = useState("");
  const [discussionQ, setDiscussionQ] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    apiFetch(`/api/reflections/${encodeURIComponent(questionId)}`)
      .then((d) => {
        setData(d);
        if (d.latest_reflection) {
          setChangedMind(d.latest_reflection.changed_mind || "수정");
          setContent(d.latest_reflection.content || "");
          setDiscussionQ(d.latest_reflection.discussion_question || "");
        }
      })
      .catch((e) => setError(e.message));
  }, [questionId]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!data) return;
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      const res = await apiFetch("/api/reflections", {
        method: "POST",
        body: JSON.stringify({
          book_id: data.book.id,
          question_id: data.question.id,
          changed_mind: changedMind,
          content,
          discussion_question: discussionQ,
        }),
      });
      setData((prev: any) => ({
        ...prev,
        latest_reflection: res.latest_reflection,
        all_base_completed: res.all_base_completed,
      }));
      setSuccess("최종 판단과 성찰일지가 저장되었습니다!");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (!data) return <div className="p-6 text-sm text-slate-500">성찰일지를 불러오는 중...</div>;

  const { book, question, baseline, logs, latest_reflection, min_answer_len, all_base_completed } = data;
  const changeKeys = Object.keys(changeTypeLabels || { 유지: "유지", 수정: "수정", 확장: "확장" });

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={() => onBackChat(question.id)} className="btn-secondary text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> 소크라테스 대화로 돌아가기
        </button>
        <button type="button" onClick={onBackBook} className="btn-secondary text-xs">
          <BookOpen className="h-3.5 w-3.5" /> 생각해볼 문제 목록
        </button>
      </div>

      <div>
        <div className="text-xs font-semibold text-navy-600">
          {book.title} · {question.stage}
        </div>
        <h2 className="text-2xl font-bold text-slate-900">📝 최종 판단과 성찰일지</h2>
        <p className="mt-1 text-sm font-medium text-slate-700">문제: {question.text}</p>
      </div>

      <div className="card bg-slate-50/70 space-y-2">
        <div className="text-xs font-bold text-navy-800">1) 처음에 내가 썼던 1차 생각 (원본)</div>
        {baseline?.evidence_quote && (
          <div className="text-xs text-slate-600">📖 원문 근거: {baseline.evidence_quote}</div>
        )}
        <p className="whitespace-pre-wrap text-sm text-slate-800">{baseline?.answer}</p>
      </div>

      <details className="card">
        <summary className="cursor-pointer text-xs font-bold text-slate-700">
          2) 소크라테스 AI와 나눈 대화 돌아보기 ({data.user_turns}턴)
        </summary>
        <div className="mt-3 space-y-2.5">
          {logs.map((row: any) => (
            <div key={row.id} className="rounded-xl bg-slate-50 p-3 text-xs">
              <div className="font-bold text-slate-600">
                {row.role === "assistant" ? "🤖 필로로그 AI" : "🧑‍🎓 나"}
                {row.flagged_error ? " 📌(메타 비평 표시)" : ""}
              </div>
              <p className="mt-1 whitespace-pre-wrap text-slate-800">{row.content}</p>
            </div>
          ))}
        </div>
      </details>

      <form onSubmit={handleSubmit} className="card space-y-4">
        <div className="rounded-xl bg-navy-50 p-3 text-xs text-navy-800">
          이 단계에서는 <strong>AI의 도움 없이</strong> 스스로 결론을 정리합니다. 책의 근거와 내 말로 생각을 써 보세요.
        </div>

        {error && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
        {success && <div className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700">{success}</div>}

        <div className="space-y-2">
          <div className="text-xs font-bold text-slate-700">AI와 대화한 뒤 처음 생각은 어떻게 달라졌나요?</div>
          {changeKeys.map((k) => (
            <label
              key={k}
              className={`flex cursor-pointer items-center gap-2.5 rounded-xl border p-3 text-sm ${
                changedMind === k ? "border-navy-600 bg-navy-50" : "border-slate-200"
              }`}
            >
              <input type="radio" checked={changedMind === k} onChange={() => setChangedMind(k)} />
              <span>{changeTypeLabels[k] || k}</span>
            </label>
          ))}
        </div>

        <div>
          <label className="mb-1.5 flex justify-between text-xs font-bold text-slate-700">
            <span>최종 판단과 그 이유 (최소 {min_answer_len}자)</span>
            <span className="text-slate-400">{content.trim().length}자</span>
          </label>
          <textarea
            rows={6}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="처음에는 ~라고 생각했지만, 책의 ~ 장면과 반대 입장을 다시 생각해 보니 최종적으로는 ~라고 판단한다."
            className="input-base"
          />
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-bold text-slate-700">
            💬 친구들과 함께 토론해 보고 싶은 나만의 질문 1개 (8자 이상)
          </label>
          <textarea
            rows={2}
            value={discussionQ}
            onChange={(e) => setDiscussionQ(e.target.value)}
            placeholder="예: 만약 내가 주인공의 친구였다면 같은 선택을 응원했을까?"
            className="input-base"
          />
        </div>

        <button type="submit" disabled={saving} className="btn-primary w-full py-3">
          <Save className="h-4 w-4" /> {saving ? "저장 중..." : "최종 판단·성찰일지 저장하기"}
        </button>
      </form>

      {latest_reflection && (
        <div className="card space-y-4 border-emerald-200 bg-emerald-50/40">
          <h3 className="text-base font-bold text-emerald-900">🌱 나의 사고 변화 요약 카드</h3>
          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 text-sm">
              <div className="mb-1 text-xs font-bold text-slate-500">처음 생각 (1차 원본)</div>
              <p className="whitespace-pre-wrap text-slate-800">{baseline?.answer}</p>
            </div>
            <div className="rounded-xl border border-emerald-200 bg-white p-3.5 text-sm">
              <div className="mb-1 text-xs font-bold text-emerald-700">
                최종 판단 ({latest_reflection.changed_mind})
              </div>
              <p className="whitespace-pre-wrap text-slate-900">{latest_reflection.content}</p>
            </div>
          </div>
          {latest_reflection.discussion_question && (
            <div className="rounded-xl bg-white p-3 text-sm font-semibold text-navy-800 border border-emerald-200">
              💬 공동체 토론에 가져갈 내 질문: {latest_reflection.discussion_question}
            </div>
          )}
          {all_base_completed && (
            <div className="rounded-xl bg-emerald-600 p-3 text-sm font-bold text-white">
              🎉 『{book.title}』의 모든 생각해볼 문제(4/4) 성찰을 완료했어요!
            </div>
          )}
          <button type="button" onClick={() => onGoCommunity(book.id)} className="btn-primary w-full">
            <Users className="h-4 w-4" /> 🗣️ 학급 탐구공동체 보드에서 친구 질문 보기 →
          </button>
        </div>
      )}
    </div>
  );
}
