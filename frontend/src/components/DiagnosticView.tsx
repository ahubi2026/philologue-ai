"use client";

import { useEffect, useState } from "react";
import { Compass } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface DiagnosticViewProps {
  onDone: () => void;
  onLevelUpdated: (level: string) => void;
}

export default function DiagnosticView({ onDone, onLevelUpdated }: DiagnosticViewProps) {
  const [sets, setSets] = useState<Record<string, any>>({});
  const [history, setHistory] = useState<any[]>([]);
  const [phase, setPhase] = useState<"pre" | "post">("pre");
  const [schoolLevel, setSchoolLevel] = useState("middle");
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/diagnostic")
      .then((d) => {
        setSets(d.sets || {});
        setHistory(d.history || []);
        if ((d.history || []).some((h: any) => h.phase === "pre")) {
          setPhase("post");
        }
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const currentSet = sets[schoolLevel];

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!currentSet) return;
    const indices = currentSet.questions.map((_: any, i: number) => answers[i]);
    if (indices.some((v: any) => v === undefined)) {
      setError("4개 문항에 모두 답을 선택해 주세요.");
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const res = await apiFetch("/api/diagnostic/submit", {
        method: "POST",
        body: JSON.stringify({ phase, school_level: schoolLevel, selected_indices: indices }),
      });
      setResult(res);
      setHistory(res.history || []);
      onLevelUpdated(res.assigned_level);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSkip() {
    await apiFetch("/api/diagnostic/skip", { method: "POST" });
    onDone();
  }

  if (loading) return <div className="p-6 text-sm text-slate-500">진단 문항을 불러오는 중...</div>;

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold text-navy-800">
            <Compass className="h-6 w-6 text-navy-600" /> 나의 독해 스타일 알아보기 (3분 QAR 미니 진단)
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            성적을 매기는 시험이 아니라, 소크라테스 AI가 나에게 가장 알맞은 깊이의 질문을 던지도록 맞추기 위한 안내입니다.
          </p>
        </div>
        <button type="button" onClick={handleSkip} className="btn-secondary text-xs">
          건너뛰고 도서 선택하기 →
        </button>
      </div>

      <div className="card grid gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">진단 구분</label>
          <select value={phase} onChange={(e) => setPhase(e.target.value as any)} className="input-base">
            <option value="pre">사전 진단 (수업 시작 전)</option>
            <option value="post">사후 진단 (수업 완료 후)</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">학교급 지문 선택</label>
          <select
            value={schoolLevel}
            onChange={(e) => {
              setSchoolLevel(e.target.value);
              setAnswers({});
              setResult(null);
            }}
            className="input-base"
          >
            {Object.entries(sets).map(([k, v]: any) => (
              <option key={k} value={k}>
                {v.label} — {v.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}

      {currentSet && (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="card bg-amber-50/60 border-amber-200">
            <h3 className="mb-2 text-base font-bold text-navy-800">📖 {currentSet.title}</h3>
            <p className="leading-7 text-slate-800 text-sm">{currentSet.passage}</p>
          </div>

          {currentSet.questions.map((q: any, idx: number) => (
            <div key={idx} className="card space-y-3">
              <div className="text-xs font-bold text-navy-600">{q.qar}</div>
              <div className="text-sm font-semibold text-slate-900">{q.text}</div>
              <div className="space-y-2">
                {q.options.map((opt: string, oi: number) => (
                  <label
                    key={oi}
                    className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 text-sm transition ${
                      answers[idx] === oi ? "border-navy-600 bg-navy-50" : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <input
                      type="radio"
                      name={`diag_q_${idx}`}
                      checked={answers[idx] === oi}
                      onChange={() => setAnswers((prev) => ({ ...prev, [idx]: oi }))}
                      className="mt-1"
                    />
                    <span>{opt}</span>
                  </label>
                ))}
              </div>
            </div>
          ))}

          <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
            {submitting ? "채점 중..." : "진단 제출하고 내 맞춤 수준 확인하기 ✅"}
          </button>
        </form>
      )}

      {result && (
        <div className="card border-emerald-300 bg-emerald-50/70 space-y-3">
          <div className="text-lg font-bold text-emerald-900">
            🎉 진단 완료: {result.score} / {result.max_score}점 → 추천 독해 수준: 「{result.assigned_label}」
          </div>
          <div className="space-y-2">
            {result.details.map((d: any) => (
              <div key={d.q_no} className="rounded-xl bg-white p-3 text-xs border border-emerald-100">
                <div className="font-bold text-slate-800">
                  {d.is_correct ? "✅" : "💡"} {d.qar}
                </div>
                <p className="mt-1 text-slate-600">{d.explanation}</p>
              </div>
            ))}
          </div>
          <button type="button" onClick={onDone} className="btn-primary w-full">
            📚 도서 선택하러 가기 →
          </button>
        </div>
      )}

      {history.length > 0 && (
        <div className="card">
          <h4 className="mb-3 text-sm font-bold text-navy-800">📊 나의 사전·사후 진단 이력</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-slate-600">
                <tr>
                  <th className="p-2">구분</th>
                  <th className="p-2">학교급</th>
                  <th className="p-2">점수</th>
                  <th className="p-2">배정 수준</th>
                  <th className="p-2">시각</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id} className="border-b last:border-0">
                    <td className="p-2 font-medium">{h.phase === "pre" ? "사전" : "사후"}</td>
                    <td className="p-2">{h.school_level}</td>
                    <td className="p-2 font-bold">
                      {h.score} / {h.max_score}
                    </td>
                    <td className="p-2">{h.assigned_level}</td>
                    <td className="p-2 text-slate-500">{String(h.created_at).replace("T", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
