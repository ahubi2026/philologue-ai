import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "필로로그 AI — 읽고, 철학적으로 묻고, 스스로 판단하다",
  description: "전통적 읽기를 보존하는 생성형 AI 기반 소크라테스식 독서교육 웹 플랫폼 (v2.0)",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">{children}</body>
    </html>
  );
}
