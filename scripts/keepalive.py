"""scripts/keepalive.py — Supabase 7일 자동 일시중지 방지(Keep-Alive) 헬스체크 스크립트

GitHub Actions 크론(.github/workflows/supabase_keepalive.yml)에서 3일마다 실행되어
1) Supabase PostgreSQL에 초경량 `SELECT 1` 쿼리를 보내 7일 미사용 일시정지(Pause)를 방지하고,
2) BACKEND_HEALTH_URL 환경변수가 설정된 경우 FastAPI 백엔드(/api/health)도 함께 깨워 둔다.
"""
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config
import db


def main() -> int:
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[Keep-Alive] Starting check at {now_utc}")

    # 1. DB Keep-Alive (DATABASE_URL이 설정되어 있으면 Supabase PostgreSQL 핑)
    if config.DATABASE_URL:
        ok = db.ping_db()
        if not ok:
            print("[Keep-Alive] ERROR: DB SELECT 1 failed.", file=sys.stderr)
            return 1
        print(f"[Keep-Alive] OK: {db.get_db_status_label()} SELECT 1 succeeded.")
    else:
        print("[Keep-Alive] INFO: DATABASE_URL not set; skipping remote DB ping.")

    # 2. 선택: FastAPI 백엔드 헬스체크 핑 (설정된 경우)
    health_url = os.getenv("BACKEND_HEALTH_URL", "").strip()
    if health_url:
        try:
            req = urllib.request.Request(health_url, headers={"User-Agent": "Philologue-KeepAlive/2.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                print(f"[Keep-Alive] OK: Backend {health_url} -> HTTP {resp.status}")
        except Exception as exc:
            print(f"[Keep-Alive] WARN: Backend ping failed ({exc})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
