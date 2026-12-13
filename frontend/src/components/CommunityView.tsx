"use client";

import { useEffect, useState } from "react";
import { MessageCircle, ThumbsUp, Trophy } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CommunityViewProps {
  initialBookId: string | null;
  responseTypes: Record<string, string>;
}

export default function CommunityView({ initialBookId, responseTypes }: CommunityViewProps) {
  const [bookFilter, setBookFilter] = useState<string>(initialBookId || "ALL");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [openCmtId, setOpenCmtId] = useState<number | null>(null);
  const [cmtType, setCmtType] = useState("agree");
  const [cmtText, setCmtText] = useState("");
  const [err, setErr] = useState("");

  async function load(bid: string) {
    setLoading(true);
    const q = bid && bid !== "ALL" ? `?book_id=${encodeURIComponent(bid)}` : "";
    try {
      const d = await apiFetch(`/api/community${q}`);
      setData(d);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load(bookFilter);
  }, [bookFilter]);

  async function handleVote(rid: number) {
    await apiFetch(`/api/community/${rid}/vote`, { method: "POST" });
    await load(bookFilter);
  }

  async function handleComment(rid: number) {
    setErr("");
    try {
      await apiFetch(`/api/community/${rid}/comments`, {
        method: "POST",
        body: JSON.stringify({ response_type: cmtType, content: cmtText }),
      });
      setCmtText("");
      setOpenCmtId(null);
      await load(bookFilter);
    } catch (e: any) {
      setErr(e.message);
    }
  }

  if (loading && !data) return <div className="p-6 text-sm text-slate-500">탐구공동체 보드를 불러오는 중...</div>;

  const items = data?.items || [];
  const top3 = data?.top3 || [];
  const books = data?.books || [];
  const respEntries = Object.entries(responseTypes || {});

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <h2 className="text-2xl font-bold text-navy-800">🗣️ 학급 탐구공동체 토론 보드</h2>
        <p className="mt-1 text-sm text-slate-600">
          친구들이 책을 읽고 만든 토론 질문을 익명으로 살펴보세요. 오늘의 교실 토론 안건을 추천하고 공감·반론·꼬리질문을
          남길 수 있어요.
        </p>
      </div>

      <div className="card flex flex-wrap items-center gap-3">
        <label className="text-xs font-bold text-slate-700">도서 필터:</label>
        <select
          value={bookFilter}
          onChange={(e) => setBookFilter(e.target.value)}
          className="input-base max-w-md"
        >
          <option value="ALL">📚 전체 도서 모아보기</option>
          {books.map((b: any) => (
            <option key={b.book_id} value={b.book_id}>
              {b.label}
            </option>
          ))}
        </select>
      </div>

      {err && <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700">{err}</div>}

      {items.length === 0 ? (
        <div className="card text-center text-sm text-slate-500">
          아직 등록된 토론 질문이 없습니다. 성찰일지에 나만의 토론 질문을 작성하면 이곳에 올라옵니다!
        </div>
      ) : (
        <>
          <div className="space-y-3">
            <h3 className="flex items-center gap-2 text-base font-bold text-navy-800">
              <Trophy className="h-4 w-4 text-amber-500" /> 오늘의 교실 토론 안건 Top 3
            </h3>
            <div className="grid gap-3 md:grid-cols-3">
              {top3.map((it: any, idx: number) => (
                <div key={it.reflection_id} className="card border-amber-200 bg-amber-50/40 space-y-2">
                  <div className="flex items-center justify-between text-xs font-bold text-amber-800">
                    <span>#{idx + 1} 추천 안건</span>
                    <span>
                      👍 {it.vote_count} · 💬 {it.comment_count}
                    </span>
                  </div>
                  <p className="text-sm font-bold text-slate-900">{it.discussion_question}</p>
                  <div className="text-xs text-slate-500">
                    {it.book_label} · {it.anon_id}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-3">
            <h3 className="text-base font-bold text-slate-800">💬 전체 토론 질문 ({items.length}건)</h3>
            {items.map((it: any) => {
              const rid = it.reflection_id;
              const isOpen = openCmtId === rid;
              return (
                <div key={rid} className="card space-y-3">
                  <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                    <div className="space-y-1">
                      <h4 className="text-base font-bold text-slate-900">💬 {it.discussion_question}</h4>
                      <p className="text-xs text-slate-500">
                        작성자: <strong>{it.anon_id}{it.is_mine ? " (내 질문)" : ""}</strong> · {it.book_label} · 생각
                        변화: {it.changed_mind || "기록됨"}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleVote(rid)}
                      className={`shrink-0 ${it.voted_by_me ? "btn-primary" : "btn-secondary"} py-1.5 text-xs`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" /> {it.voted_by_me ? "추천됨" : "추천"} ({it.vote_count})
                    </button>
                  </div>

                  <details className="rounded-xl bg-slate-50 p-3 text-xs">
                    <summary className="cursor-pointer font-semibold text-slate-600">
                      📝 이 독자의 최종 판단 요약 보기
                    </summary>
                    <p className="mt-2 whitespace-pre-wrap text-slate-800">{it.final_judgment}</p>
                  </details>

                  {it.comments?.length > 0 && (
                    <div className="space-y-1.5 border-l-2 border-navy-200 pl-3">
                      {it.comments.map((c: any) => (
                        <div key={c.id} className="text-xs text-slate-700">
                          <span className="font-bold text-navy-700">
                            {responseTypes[c.response_type] || c.response_type}
                          </span>{" "}
                          · <span className="text-slate-400">{c.anon_id}</span>: {c.content}
                        </div>
                      ))}
                    </div>
                  )}

                  <div>
                    <button
                      type="button"
                      onClick={() => setOpenCmtId(isOpen ? null : rid)}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-navy-600 hover:underline"
                    >
                      <MessageCircle className="h-3.5 w-3.5" /> 한 줄 의견 남기기 (현재 {it.comment_count}개)
                    </button>
                    {isOpen && (
                      <div className="mt-2.5 space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
                        <div className="flex flex-wrap gap-3 text-xs">
                          {respEntries.map(([k, lb]) => (
                            <label key={k} className="flex cursor-pointer items-center gap-1.5">
                              <input type="radio" checked={cmtType === k} onChange={() => setCmtType(k)} />
                              <span>{lb}</span>
                            </label>
                          ))}
                        </div>
                        <textarea
                          rows={2}
                          value={cmtText}
                          onChange={(e) => setCmtText(e.target.value)}
                          placeholder="근거를 담아 존중하는 말투로 한 줄 의견을 적어 주세요..."
                          className="input-base text-xs"
                        />
                        <button
                          type="button"
                          onClick={() => handleComment(rid)}
                          className="btn-primary py-1.5 text-xs"
                        >
                          의견 등록
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
