"use client";

import { useEffect, useRef, useState } from "react";
import { AlertTriangle, ArrowLeft, BookOpen, Send } from "lucide-react";
import { apiFetch, streamChat } from "@/lib/api";

interface ChatViewProps {
  questionId: string;
  preferredProvider: string;
  aiErrorTypes: Record<string, string>;
  readingLevels: Record<string, string>;
  userRole: string;
  userLevel: string;
  onBackWrite: (questionId: string) => void;
  onBackBook: () => void;
  onGoReflect: (questionId: string) => void;
  onTodayCallsUpdate: (calls: number) => void;
}

export default function ChatView({
  questionId,
  preferredProvider,
  aiErrorTypes,
  readingLevels,
  userRole,
  userLevel,
  onBackWrite,
  onBackBook,
  onGoReflect,
  onTodayCallsUpdate,
}: ChatViewProps) {
  const [state, setState] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [streamingText, setStreamingText] = useState("");
  const [pendingUserText, setPendingUserText] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [showPrompt, setShowPrompt] = useState(false);

  // Meta-reader critique panel per log_id
  const [openCritiqueId, setOpenCritiqueId] = useState<number | null>(null);
  const [critType, setCritType] = useState("hallucination");
  const [critNote, setCritNote] = useState("");
  const [critSaving, setCritSaving] = useState(false);

  const openingTriggeredRef = useRef<string>("");

  async function loadChat() {
    const d = await apiFetch(`/api/chat/${encodeURIComponent(questionId)}`);
    setState(d);
    setLogs(d.logs || []);
    onTodayCallsUpdate(d.today_ai_calls || 0);
    return d;
  }

  useEffect(() => {
    setError("");
    setNotice("");
    setStreamingText("");
    setPendingUserText("");
    loadChat()
      .then((d) => {
        if ((d.logs || []).length === 0 && openingTriggeredRef.current !== questionId) {
          openingTriggeredRef.current = questionId;
          triggerStream("");
        }
      })
      .catch((e) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questionId]);

  async function triggerStream(msg: string) {
    setError("");
    setStreaming(true);
    setStreamingText("");
    if (msg) setPendingUserText(msg);

    await streamChat(
      questionId,
      { message: msg, preferred_provider: preferredProvider },
      {
        onNotice: (m) => setNotice(m),
        onChunk: (piece) => setStreamingText((prev) => prev + piece),
        onDone: async (payload) => {
          setStreaming(false);
          setStreamingText("");
          setPendingUserText("");
          if (typeof payload.today_ai_calls === "number") {
            onTodayCallsUpdate(payload.today_ai_calls);
          }
          await loadChat();
        },
        onError: (msgErr) => {
          setStreaming(false);
          setStreamingText("");
          setPendingUserText("");
          setError(msgErr);
        },
      }
    );
  }

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    const cleaned = input.trim();
    if (!cleaned || streaming) return;
    setInput("");
    await triggerStream(cleaned);
  }

  async function handleSaveCritique(logId: number) {
    setCritSaving(true);
    setError("");
    try {
      await apiFetch(`/api/chat/${logId}/critique`, {
        method: "POST",
        body: JSON.stringify({ error_type: critType, error_note: critNote }),
      });
      setOpenCritiqueId(null);
      await loadChat();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setCritSaving(false);
    }
  }

  async function handleClearCritique(logId: number) {
    await apiFetch(`/api/chat/${logId}/critique`, { method: "DELETE" });
    setOpenCritiqueId(null);
    await loadChat();
  }

  if (!state && !error) return <div className="p-6 text-sm text-slate-500">소크라테스 대화방을 여는 중...</div>;
  if (!state && error) {
    return (
      <div className="mx-auto max-w-2xl space-y-3 p-4">
        <div className="rounded-xl bg-rose-50 p-4 text-sm text-rose-700">{error}</div>
        <button type="button" onClick={() => onBackWrite(questionId)} className="btn-secondary text-xs">
          ← 1차 생각 쓰기로 돌아가기
        </button>
      </div>
    );
  }

  const { book, question, baseline, user_turns, max_turns, today_ai_calls, daily_ai_quota, research_control } = state;
  const isStudent = userRole !== "teacher";
  const quotaExceeded = isStudent && daily_ai_quota > 0 && preferredProvider !== "demo" && today_ai_calls >= daily_ai_quota;
  const canReflect = user_turns >= 1;
  const errEntries = Object.entries(aiErrorTypes || {});

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={() => onBackWrite(question.id)} className="btn-secondary text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> 1차 생각(원본) 보기
        </button>
        <button type="button" onClick={onBackBook} className="btn-secondary text-xs">
          <BookOpen className="h-3.5 w-3.5" /> 생각해볼 문제 목록
        </button>
      </div>

      <div className="space-y-1">
        <div className="text-xs font-semibold text-navy-600">
          {book.title} · {question.stage}
        </div>
        <h2 className="text-xl font-bold text-slate-900">🤖 {question.text}</h2>
        <div className="flex flex-wrap gap-3 text-xs text-slate-500">
          <span>
            독해 수준: <strong className="text-slate-700">{readingLevels[userLevel] || userLevel}</strong>
          </span>
          <span>
            대화 진행:{" "}
            <strong className="text-slate-700">
              {user_turns} / {max_turns}턴
            </strong>
          </span>
          {isStudent && daily_ai_quota > 0 && (
            <span>
              오늘 AI 사용:{" "}
              <strong className="text-slate-700">
                {today_ai_calls} / {daily_ai_quota}회
              </strong>
            </span>
          )}
        </div>
        {research_control?.adaptive_turn_cap && userLevel === "advanced" && (
          <p className="text-xs text-navy-600">
            💡 심화 수준은 과도한 AI 개입을 줄이기 위해 핵심 반론 중심 최대 4턴으로 운영됩니다. (Etkin 외, 2025)
          </p>
        )}
      </div>

      {notice && <div className="rounded-xl bg-blue-50 p-3 text-xs text-blue-800">ℹ️ {notice}</div>}
      {error && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}

      {/* 잠금된 1차 해석 원본 비교 카드 */}
      <details open className="card bg-slate-50/80">
        <summary className="cursor-pointer text-xs font-bold text-navy-800">
          🔒 내가 먼저 쓴 1차 생각 원본 보기 (잠금 보존)
        </summary>
        <div className="mt-3 space-y-2 text-sm">
          {baseline?.evidence_quote && (
            <div className="rounded-lg bg-white p-2.5 text-xs text-slate-700 border border-slate-200">
              <strong>📖 내가 찾은 원문 근거:</strong> {baseline.evidence_quote}
            </div>
          )}
          <p className="whitespace-pre-wrap text-slate-800">{baseline?.answer}</p>
        </div>
      </details>

      {/* 대화 로그 */}
      <div className="space-y-3">
        {logs.map((row) => {
          const isAi = row.role === "assistant";
          const flagged = Boolean(row.flagged_error);
          const isEditing = openCritiqueId === row.id;
          return (
            <div
              key={row.id}
              className={`rounded-2xl border p-4 ${
                isAi ? "border-slate-200 bg-white" : "ml-6 border-navy-200 bg-navy-50/70"
              }`}
            >
              <div className="mb-1.5 flex items-center justify-between text-xs font-bold text-slate-500">
                <span>{isAi ? "🤖 필로로그 AI" : "🧑‍🎓 나"}</span>
                <span>{row.turn_no > 0 ? `${row.turn_no}턴` : "첫 질문"}</span>
              </div>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-900">{row.content}</p>

              {isAi && (
                <div className="mt-3 border-t border-slate-100 pt-2.5">
                  {flagged && (
                    <div className="mb-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                      📌 <strong>메타 독자 비평 기록됨</strong> (
                      {aiErrorTypes[row.error_type] || "오류·편향 의심"})
                      {row.error_note ? ` — ${row.error_note}` : ""}
                    </div>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      if (isEditing) {
                        setOpenCritiqueId(null);
                      } else {
                        setOpenCritiqueId(row.id);
                        setCritType(row.error_type || "hallucination");
                        setCritNote(row.error_note || "");
                      }
                    }}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-navy-700"
                  >
                    <AlertTriangle className="h-3.5 w-3.5" />
                    {flagged
                      ? "내 메타 독자 비평 수정·취소"
                      : "🔍 메타 독자 점검: AI 답변에 오류·아첨·비약이 있나요?"}
                  </button>

                  {isEditing && (
                    <div className="mt-2.5 space-y-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3">
                      <div className="space-y-1.5 text-xs">
                        {errEntries.map(([k, label]) => (
                          <label key={k} className="flex cursor-pointer items-center gap-2 text-slate-800">
                            <input
                              type="radio"
                              name={`crit_${row.id}`}
                              checked={critType === k}
                              onChange={() => setCritType(k)}
                            />
                            <span>{label}</span>
                          </label>
                        ))}
                      </div>
                      <textarea
                        rows={2}
                        value={critNote}
                        onChange={(e) => setCritNote(e.target.value)}
                        placeholder="원문과 대조한 내 생각·근거 1문장 (예: 책 42쪽에서는 주인공이 도망치지 않았어요.)"
                        className="input-base text-xs"
                      />
                      <div className="flex gap-2">
                        <button
                          type="button"
                          disabled={critSaving}
                          onClick={() => handleSaveCritique(row.id)}
                          className="btn-primary py-1.5 text-xs"
                        >
                          비평 기록 저장 📌
                        </button>
                        {flagged && (
                          <button
                            type="button"
                            onClick={() => handleClearCritique(row.id)}
                            className="btn-secondary py-1.5 text-xs"
                          >
                            표시 취소
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}

        {/* 실시간 스트리밍 중 표시 */}
        {pendingUserText && (
          <div className="ml-6 rounded-2xl border border-navy-200 bg-navy-50/70 p-4">
            <div className="mb-1 text-xs font-bold text-slate-500">🧑‍🎓 나</div>
            <p className="whitespace-pre-wrap text-sm text-slate-900">{pendingUserText}</p>
          </div>
        )}
        {streaming && (
          <div className="rounded-2xl border border-navy-300 bg-white p-4 shadow-sm">
            <div className="mb-1 text-xs font-bold text-navy-600">🤖 필로로그 AI (실시간 응답 중...)</div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-900">
              {streamingText || "생각을 읽고 질문을 준비하고 있어요..."}
              <span className="ml-1 inline-block h-4 w-1.5 animate-pulse bg-navy-600 align-middle" />
            </p>
          </div>
        )}
      </div>

      {/* 입력창 또는 종료 안내 */}
      {user_turns >= max_turns ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          🎉 이 문항의 소크라테스 대화({max_turns}턴)를 마쳤어요! 이제 아래 버튼을 눌러 AI 도움 없이 최종 판단과
          성찰일지를 정리해 보세요.
        </div>
      ) : quotaExceeded ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          오늘의 AI 대화 한도({daily_ai_quota}회)를 모두 사용했어요. 지금까지 나눈 대화를 바탕으로 성찰일지를 정리하거나
          데모 모드로 연습할 수 있어요.
        </div>
      ) : (
        <form onSubmit={handleSend} className="card space-y-2 p-3">
          <div className="text-[11px] text-slate-500">
            🔒 대화창에 실명·학교·연락처 등 개인정보를 입력하지 마세요. (자동 감지 시 전송 차단)
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              disabled={streaming}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="책의 장면이나 이유를 떠올리며 내 생각을 적어 보세요..."
              className="input-base flex-1"
            />
            <button type="submit" disabled={streaming || !input.trim()} className="btn-primary shrink-0 px-5">
              <Send className="h-4 w-4" /> 보내기
            </button>
          </div>
        </form>
      )}

      <button
        type="button"
        disabled={!canReflect || streaming}
        onClick={() => onGoReflect(question.id)}
        className="btn-primary w-full py-3"
      >
        📝 최종 판단·성찰일지 쓰기 →
      </button>
      {!canReflect && (
        <p className="text-center text-xs text-slate-500">
          소크라테스 AI의 질문에 최소 1번 이상 답한 뒤 최종 판단을 정리할 수 있어요.
        </p>
      )}

      <div className="card p-3">
        <button
          type="button"
          onClick={() => setShowPrompt(!showPrompt)}
          className="text-xs font-semibold text-slate-500 hover:text-navy-700"
        >
          🔍 교사·연구자 확인용: 현재 적용된 소크라테스 프롬프트 {showPrompt ? "접기 ▲" : "보기 ▼"}
        </button>
        {showPrompt && (
          <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap rounded-xl bg-slate-900 p-3 text-xs text-slate-100">
            {state.prompt_preview}
          </pre>
        )}
      </div>
    </div>
  );
}
