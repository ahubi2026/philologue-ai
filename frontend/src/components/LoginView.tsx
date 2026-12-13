"use client";

import { useState } from "react";
import { BookOpen, Lock, ShieldCheck, UserPlus } from "lucide-react";
import { apiFetch, saveToken } from "@/lib/api";

interface LoginViewProps {
  onSuccess: (sessionPayload: any) => void;
}

export default function LoginView({ onSuccess }: LoginViewProps) {
  const [tab, setTab] = useState<"login" | "signup">("login");

  // Login state
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);

  // Signup state
  const [newId, setNewId] = useState("");
  const [nickname, setNickname] = useState("");
  const [pw1, setPw1] = useState("");
  const [pw2, setPw2] = useState("");
  const [showTeacher, setShowTeacher] = useState(false);
  const [teacherCode, setTeacherCode] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    setLoading(true);
    try {
      const data = await apiFetch("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password, remember_refresh: remember }),
      });
      saveToken(data.token, remember);
      onSuccess(data);
    } catch (err: any) {
      setError(err.message || "로그인에 실패했습니다.");
    } finally {
      setLoading(false);
    }
  }

  async function handleSignup(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    if (pw1 !== pw2) {
      setError("비밀번호와 비밀번호 확인이 다릅니다.");
      return;
    }
    setLoading(true);
    try {
      const data = await apiFetch("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify({
          username: newId,
          nickname,
          password: pw1,
          teacher_code: teacherCode,
        }),
      });
      setNotice(data.message || "회원가입이 완료되었습니다. 로그인해 주세요.");
      setTab("login");
      setUsername(newId);
      setPassword("");
    } catch (err: any) {
      setError(err.message || "회원가입에 실패했습니다.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-gradient-to-br from-slate-100 via-slate-50 to-navy-50 px-4 py-10">
      {/* 화면 횡폭이 아무리 커져도 420px 고정 폭을 유지하는 중앙 카드 */}
      <div className="w-full max-w-[420px] shrink-0">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-navy-700 text-white shadow-md">
            <BookOpen className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-navy-800">필로로그 AI</h1>
          <p className="mt-1 text-sm text-slate-600">읽고, 철학적으로 묻고, 스스로 판단하다</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-lg shadow-slate-200/60">
          <div className="mb-5 grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-sm font-semibold">
            <button
              type="button"
              onClick={() => {
                setTab("login");
                setError("");
              }}
              className={`rounded-lg py-2 transition ${
                tab === "login" ? "bg-white text-navy-800 shadow-sm" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              로그인
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("signup");
                setError("");
                setNotice("");
              }}
              className={`rounded-lg py-2 transition ${
                tab === "signup" ? "bg-white text-navy-800 shadow-sm" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              회원가입
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}
          {notice && (
            <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-700">
              {notice}
            </div>
          )}

          {tab === "login" ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">아이디</label>
                <input
                  type="text"
                  required
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="아이디를 입력하세요"
                  className="input-base"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">비밀번호</label>
                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="비밀번호를 입력하세요"
                  className="input-base"
                />
              </div>

              <label className="flex cursor-pointer items-start gap-2.5 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-navy-700"
                />
                <span>
                  <strong className="text-slate-800">새로고침(F5) 시 로그인 유지</strong>
                  <br />
                  학교 공용 PC에서는 체크를 해제하세요 (탭을 닫으면 즉시 로그아웃)
                </span>
              </label>

              <button type="submit" disabled={loading} className="btn-primary w-full py-3">
                <Lock className="h-4 w-4" />
                {loading ? "로그인 중..." : "로그인"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleSignup} className="space-y-3.5">
              <div className="rounded-xl bg-navy-50 px-3.5 py-2.5 text-xs text-navy-800">
                실명 대신 <strong>별명(닉네임)</strong>을 사용해 주세요. 비밀번호는 PBKDF2 해시로 안전하게 보관됩니다.
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">아이디 (영문·숫자·밑줄 4~20자)</label>
                <input
                  type="text"
                  required
                  value={newId}
                  onChange={(e) => setNewId(e.target.value)}
                  placeholder="예: reader01"
                  className="input-base"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">별명 (1~10자)</label>
                <input
                  type="text"
                  required
                  value={nickname}
                  onChange={(e) => setNickname(e.target.value)}
                  placeholder="예: 철학독서가"
                  className="input-base"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">비밀번호 (6자 이상)</label>
                <input
                  type="password"
                  required
                  value={pw1}
                  onChange={(e) => setPw1(e.target.value)}
                  className="input-base"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">비밀번호 확인</label>
                <input
                  type="password"
                  required
                  value={pw2}
                  onChange={(e) => setPw2(e.target.value)}
                  className="input-base"
                />
              </div>

              <div className="rounded-xl border border-slate-200 p-3">
                <button
                  type="button"
                  onClick={() => setShowTeacher(!showTeacher)}
                  className="flex w-full items-center justify-between text-xs font-semibold text-slate-700"
                >
                  <span>👩‍🏫 교사·연구자 계정으로 가입하기 (학생은 비워 두세요)</span>
                  <span>{showTeacher ? "▲" : "▼"}</span>
                </button>
                {showTeacher && (
                  <input
                    type="password"
                    value={teacherCode}
                    onChange={(e) => setTeacherCode(e.target.value)}
                    placeholder="교사 초대 코드 입력"
                    className="input-base mt-2.5"
                  />
                )}
              </div>

              <button type="submit" disabled={loading} className="btn-primary w-full py-3">
                <UserPlus className="h-4 w-4" />
                {loading ? "가입 처리 중..." : "회원가입"}
              </button>
            </form>
          )}
        </div>

        <p className="mt-4 flex items-center justify-center gap-1.5 text-xs text-slate-500">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
          Philologue AI v2.0 · 개인정보 보호 &amp; 세션 해시 보안 적용
        </p>
      </div>
    </div>
  );
}
