export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000").replace(/\/+$/, "");

const TOKEN_KEY = "philologue_session_token";
const REMEMBER_KEY = "philologue_remember_mode";

export function saveToken(token: string, rememberRefresh: boolean): void {
  if (typeof window === "undefined") return;
  if (rememberRefresh) {
    window.localStorage.setItem(TOKEN_KEY, token);
    window.localStorage.setItem(REMEMBER_KEY, "1");
    window.sessionStorage.removeItem(TOKEN_KEY);
  } else {
    // 공용 PC 보호 모드: 탭 닫으면 즉시 삭제되는 sessionStorage만 사용
    window.sessionStorage.setItem(TOKEN_KEY, token);
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.setItem(REMEMBER_KEY, "0");
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY) || window.localStorage.getItem(TOKEN_KEY);
}

export function isRememberMode(): boolean {
  if (typeof window === "undefined") return true;
  return window.localStorage.getItem(REMEMBER_KEY) !== "0";
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(REMEMBER_KEY);
  window.sessionStorage.removeItem(TOKEN_KEY);
}

export async function apiFetch<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers || {});
  if (!headers.has("Content-Type") && init.body && typeof init.body === "string") {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!resp.ok) {
    let detail = `요청 오류 (HTTP ${resp.status})`;
    try {
      const errJson = await resp.json();
      if (errJson?.detail) detail = String(errJson.detail);
    } catch {
      // ignore json parse error
    }
    if (resp.status === 401 && token) {
      clearToken();
    }
    throw new Error(detail);
  }
  return resp.json();
}

export async function downloadCsv(dataset: string, maskPii: boolean): Promise<void> {
  const token = getToken();
  const resp = await fetch(`${API_BASE}/api/teacher/export/${dataset}?mask_pii=${maskPii ? "true" : "false"}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!resp.ok) {
    throw new Error(`CSV 다운로드 실패 (HTTP ${resp.status})`);
  }
  const blob = await resp.blob();
  const cd = resp.headers.get("Content-Disposition") || "";
  const match = cd.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : `philologue_${dataset}.csv`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export interface StreamCallbacks {
  onChunk: (text: string) => void;
  onNotice?: (msg: string) => void;
  onDone: (payload: any) => void;
  onError: (msg: string) => void;
}

export async function streamChat(
  questionId: string,
  body: { message: string; preferred_provider?: string },
  cb: StreamCallbacks
): Promise<void> {
  const token = getToken();
  const resp = await fetch(`${API_BASE}/api/chat/${encodeURIComponent(questionId)}/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!resp.ok || !resp.body) {
    let detail = `스트리밍 연결 오류 (HTTP ${resp.status})`;
    try {
      const errJson = await resp.json();
      if (errJson?.detail) detail = String(errJson.detail);
    } catch {
      // ignore
    }
    cb.onError(detail);
    return;
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";
    for (const raw of lines) {
      const line = raw.trim();
      if (!line.startsWith("data:")) continue;
      const jsonStr = line.slice(5).trim();
      if (!jsonStr) continue;
      try {
        const evt = JSON.parse(jsonStr);
        if (evt.type === "chunk") cb.onChunk(evt.text || "");
        else if (evt.type === "notice" && cb.onNotice) cb.onNotice(evt.message || "");
        else if (evt.type === "done") cb.onDone(evt);
        else if (evt.type === "error") cb.onError(evt.message || "AI 응답 오류");
      } catch {
        // ignore partial json
      }
    }
  }
}
