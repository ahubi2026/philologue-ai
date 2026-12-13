"use client";

import { useEffect, useState } from "react";
import { BookOpen, Compass, GraduationCap, LogOut, Menu, Users, X } from "lucide-react";
import { apiFetch, clearToken, getToken, isRememberMode } from "@/lib/api";
import ChatView from "@/components/ChatView";
import CommunityView from "@/components/CommunityView";
import DiagnosticView from "@/components/DiagnosticView";
import LibraryView from "@/components/LibraryView";
import LoginView from "@/components/LoginView";
import PledgeView from "@/components/PledgeView";
import ReflectionView from "@/components/ReflectionView";
import TeacherDashboard from "@/components/TeacherDashboard";
import WritingView from "@/components/WritingView";

type PageKey = "library" | "write" | "chat" | "reflect" | "diagnostic" | "community" | "teacher";

export default function HomePage() {
  const [booting, setBooting] = useState(true);
  const [session, setSession] = useState<any>(null);
  const [page, setPage] = useState<PageKey>("library");
  const [gradeId, setGradeId] = useState<string | null>(null);
  const [bookId, setBookId] = useState<string | null>(null);
  const [questionId, setQuestionId] = useState<string | null>(null);
  const [provider, setProvider] = useState<string>("gemini");
  const [todayCalls, setTodayCalls] = useState<number>(0);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  function applySession(data: any, resetRoute = false) {
    setSession(data);
    setTodayCalls(data.today_ai_calls || 0);
    const ctrl = data.research_control;
    if (data.user?.role !== "teacher" && ctrl?.research_lock_mode) {
      setProvider(ctrl.locked_provider);
    } else if (resetRoute) {
      setProvider(data.default_provider || "gemini");
    }
    if (resetRoute) {
      if (data.user?.role === "teacher") setPage("teacher");
      else if (data.needs_diagnostic) setPage("diagnostic");
      else setPage("library");
    }
  }

  useEffect(() => {
    const tok = getToken();
    if (!tok) {
      setBooting(false);
      return;
    }
    apiFetch("/api/auth/me")
      .then((d) => applySession(d, true))
      .catch(() => clearToken())
      .finally(() => setBooting(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleLogout() {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    clearToken();
    setSession(null);
    setGradeId(null);
    setBookId(null);
    setQuestionId(null);
    setPage("library");
  }

  async function handleChangeLevel(newLevel: string) {
    try {
      const updated = await apiFetch("/api/auth/reading-level", {
        method: "PUT",
        body: JSON.stringify({ reading_level: newLevel }),
      });
      applySession(updated, false);
    } catch {
      // ignore
    }
  }

  if (booting) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        📖 필로로그 AI를 준비하고 있어요...
      </div>
    );
  }

  if (!session?.user) {
    return <LoginView onSuccess={(data) => applySession(data, true)} />;
  }

  const user = session.user;
  const isTeacher = user.role === "teacher";
  const ctrl = session.research_control || {};
  const lockedForStudent = !isTeacher && Boolean(ctrl.research_lock_mode);
  const providers = session.providers || {};
  const readingLevels = session.reading_levels || { basic: "기초", standard: "표준", advanced: "심화" };

  if (!isTeacher && !user.pledge_agreed) {
    return (
      <div className="min-h-screen bg-slate-50 px-4 py-6">
        <PledgeView nickname={user.nickname} onAgreed={(d) => applySession(d, true)} />
      </div>
    );
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-navy-700 text-white">
              <BookOpen className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-navy-800">필로로그 AI</div>
              <div className="text-[11px] text-slate-500">
                {user.nickname} 님 {isTeacher ? "👩‍🏫(교사)" : ""}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-1.5">
          {isTeacher && (
            <button
              type="button"
              onClick={() => {
                setPage("teacher");
                setMobileMenuOpen(false);
              }}
              className={`flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                page === "teacher" ? "bg-navy-700 text-white" : "text-slate-700 hover:bg-slate-100"
              }`}
            >
              <GraduationCap className="h-4 w-4" /> 교사·연구자 대시보드
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              setPage("library");
              setGradeId(null);
              setBookId(null);
              setQuestionId(null);
              setMobileMenuOpen(false);
            }}
            className={`flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              ["library", "write", "chat", "reflect"].includes(page)
                ? "bg-navy-100 text-navy-800"
                : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <BookOpen className="h-4 w-4" /> 처음으로 (학년·도서)
          </button>
          <button
            type="button"
            onClick={() => {
              setPage("diagnostic");
              setMobileMenuOpen(false);
            }}
            className={`flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              page === "diagnostic" ? "bg-navy-100 text-navy-800" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Compass className="h-4 w-4" /> 독해 수준 진단 (사전/사후)
          </button>
          <button
            type="button"
            onClick={() => {
              setPage("community");
              setMobileMenuOpen(false);
            }}
            className={`flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              page === "community" ? "bg-navy-100 text-navy-800" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            <Users className="h-4 w-4" /> 학급 탐구공동체 보드
          </button>
        </nav>

        <div className="space-y-3 border-t border-slate-200 pt-4">
          <div className="text-xs font-bold text-slate-600">⚙️ 대화 설정</div>
          {lockedForStudent ? (
            <div className="rounded-xl bg-amber-50 p-2.5 text-xs text-amber-900 space-y-1">
              <div className="font-bold">🧪 수업·연구 통제 모드 적용 중</div>
              <div>AI 엔진: {providers[ctrl.locked_provider]?.label || ctrl.locked_provider} (고정)</div>
              <div>독해 수준: {readingLevels[user.reading_level] || user.reading_level} (고정)</div>
            </div>
          ) : (
            <>
              <div>
                <label className="mb-1 block text-[11px] font-semibold text-slate-500">AI 엔진</label>
                <select
                  value={provider}
                  onChange={(e) => setProvider(e.target.value)}
                  className="input-base py-1.5 text-xs"
                >
                  {Object.entries(providers).map(([k, v]: any) => (
                    <option key={k} value={k}>
                      {v.label}
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-[11px] text-slate-400">{providers[provider]?.status}</p>
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-semibold text-slate-500">독해 수준(질문 난이도)</label>
                <select
                  value={user.reading_level || "standard"}
                  onChange={(e) => handleChangeLevel(e.target.value)}
                  className="input-base py-1.5 text-xs"
                >
                  {Object.entries(readingLevels).map(([k, lb]: any) => (
                    <option key={k} value={k}>
                      {lb}
                    </option>
                  ))}
                </select>
              </div>
            </>
          )}
          {!isTeacher && session.daily_ai_quota > 0 && (
            <div className="rounded-xl bg-slate-100 px-3 py-2 text-xs text-slate-700">
              📊 오늘 AI 사용: <strong>{todayCalls} / {session.daily_ai_quota}회</strong>
            </div>
          )}
        </div>
      </div>

      <div className="space-y-2 border-t border-slate-200 pt-3">
        <div className="text-[11px] text-slate-400">
          {isRememberMode()
            ? `🔒 비활동 ${session.session_idle_minutes || 120}분 후 자동 만료`
            : "🔒 공용 PC 보호 모드 (탭 닫으면 만료)"}
        </div>
        <button type="button" onClick={handleLogout} className="btn-secondary w-full py-2 text-xs">
          <LogOut className="h-3.5 w-3.5" /> 로그아웃
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-72 bg-white shadow-xl">{sidebarContent}</div>
          <div className="flex-1 bg-black/40" onClick={() => setMobileMenuOpen(false)} />
        </div>
      )}

      {/* Main Canvas */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            className="rounded-lg border border-slate-200 p-1.5 text-slate-700"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold text-navy-800">📖 필로로그 AI</span>
          <span className="text-xs text-slate-500">{user.nickname}</span>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-8">
          {page === "teacher" && isTeacher && (
            <TeacherDashboard
              readingLevels={readingLevels}
              providers={providers}
              dbStatus={session.db_status || ""}
            />
          )}
          {page === "diagnostic" && (
            <DiagnosticView
              onDone={() => setPage("library")}
              onLevelUpdated={(lv) =>
                setSession((prev: any) => ({ ...prev, user: { ...prev.user, reading_level: lv } }))
              }
            />
          )}
          {page === "community" && (
            <CommunityView
              initialBookId={bookId}
              responseTypes={session.community_response_types || {}}
            />
          )}
          {page === "library" && (
            <LibraryView
              nickname={user.nickname}
              selectedGradeId={gradeId}
              selectedBookId={bookId}
              onSelectGrade={setGradeId}
              onSelectBook={setBookId}
              onOpenQuestion={(bid, qid, mode) => {
                setBookId(bid);
                setQuestionId(qid);
                setPage(mode);
              }}
            />
          )}
          {page === "write" && questionId && (
            <WritingView
              questionId={questionId}
              onBackBook={() => setPage("library")}
              onGoChat={(qid) => {
                setQuestionId(qid);
                setPage("chat");
              }}
              onGoQuestion={(qid) => setQuestionId(qid)}
            />
          )}
          {page === "chat" && questionId && (
            <ChatView
              questionId={questionId}
              preferredProvider={provider}
              aiErrorTypes={session.ai_error_types || {}}
              readingLevels={readingLevels}
              userRole={user.role}
              userLevel={user.reading_level || "standard"}
              onBackWrite={(qid) => {
                setQuestionId(qid);
                setPage("write");
              }}
              onBackBook={() => setPage("library")}
              onGoReflect={(qid) => {
                setQuestionId(qid);
                setPage("reflect");
              }}
              onTodayCallsUpdate={setTodayCalls}
            />
          )}
          {page === "reflect" && questionId && (
            <ReflectionView
              questionId={questionId}
              changeTypeLabels={session.change_type_labels || {}}
              onBackChat={(qid) => {
                setQuestionId(qid);
                setPage("chat");
              }}
              onBackBook={() => setPage("library")}
              onGoCommunity={(bid) => {
                setBookId(bid);
                setPage("community");
              }}
            />
          )}
        </main>
      </div>
    </div>
  );
}
