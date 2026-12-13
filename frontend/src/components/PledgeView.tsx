"use client";

import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface PledgeViewProps {
  nickname: string;
  onAgreed: (sessionPayload: any) => void;
}

export default function PledgeView({ nickname, onAgreed }: PledgeViewProps) {
  const [c1, setC1] = useState(false);
  const [c2, setC2] = useState(false);
  const [c3, setC3] = useState(false);
  const [loading, setLoading] = useState(false);

  async function handleAgree() {
    setLoading(true);
    try {
      const data = await apiFetch("/api/auth/pledge", { method: "POST" });
      onAgreed(data);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl py-6">
      <div className="card space-y-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-100 text-navy-700">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-navy-800">🧭 필로로그 AI 사용 약속</h2>
            <p className="text-sm text-slate-600">
              <strong>{nickname}</strong> 님, 소크라테스 AI와 함께 읽기 전에 세 가지 약속을 확인해 주세요.
            </p>
          </div>
        </div>

        <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm">
          <label className="flex cursor-pointer items-start gap-3">
            <input type="checkbox" checked={c1} onChange={(e) => setC1(e.target.checked)} className="mt-1 h-4 w-4" />
            <span>
              1. AI와 대화하기 전에 책을 직접 읽고 <strong>원문 근거와 내 생각을 먼저</strong> 적겠습니다.
            </span>
          </label>
          <label className="flex cursor-pointer items-start gap-3">
            <input type="checkbox" checked={c2} onChange={(e) => setC2(e.target.checked)} className="mt-1 h-4 w-4" />
            <span>
              2. AI는 정답을 알려주는 선생님이 아니며, <strong>책에 없는 내용을 틀리게 말하거나 무조건 칭찬(아첨)할 수도 있음</strong>을 알고 원문과 대조하겠습니다.
            </span>
          </label>
          <label className="flex cursor-pointer items-start gap-3">
            <input type="checkbox" checked={c3} onChange={(e) => setC3(e.target.checked)} className="mt-1 h-4 w-4" />
            <span>
              3. 대화창에 내 <strong>실명·학교·연락처 등 개인정보를 입력하지 않겠습니다.</strong>
            </span>
          </label>
        </div>

        <button
          type="button"
          disabled={!(c1 && c2 && c3) || loading}
          onClick={handleAgree}
          className="btn-primary w-full py-3"
        >
          {loading ? "저장 중..." : "약속하고 시작하기 →"}
        </button>
      </div>
    </div>
  );
}
