"""pii_guard.py — 학습자 입력 텍스트 내 개인정보(PII) 사전 감지 및 경고 필터

초·중·고 학습자가 1차 해석·AI 대화·성찰일지에 실수로
전화번호, 주민등록번호, 이메일 주소, 소속 학교·학년·반 등을 입력하지 않도록
DB 저장 및 외부 LLM 전송 전에 검사한다.
"""
import re

# 1) 휴대전화번호 (010-1234-5678, 010 1234 5678, 01012345678)
_MOBILE_RE = re.compile(r"(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)")

# 2) 일반 유선전화번호 (02-123-4567, 031-1234-5678 등 — 반드시 구분자 포함)
_LANDLINE_RE = re.compile(r"(?<!\d)0(?:2|[3-6]\d)[-\s.]\d{3,4}[-\s.]\d{4}(?!\d)")

# 3) 주민등록번호 형식 (YYMMDD-1234567)
_RRN_RE = re.compile(r"(?<!\d)\d{6}\s*-\s*[1-4]\d{6}(?!\d)")

# 4) 이메일 주소
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# 5) 구체적 학교명 + 학년·반 조합 (예: "한빛초등학교 5학년 2반", "서연중 1-3")
# 문학 작품 속 일반 표현("중학교에 입학한 주인공")에는 오탐지되지 않도록 학교명+학년반 결합만 감지
_SCHOOL_CLASS_RE = re.compile(
    r"[가-힣]{2,10}(?:초등학교|중학교|고등학교|초|중|고)\s*\d{1,2}\s*(?:학년\s*\d{1,2}\s*반|-\s*\d{1,2}(?:\s*반)?)"
)

_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("휴대전화번호", _MOBILE_RE),
    ("전화번호", _LANDLINE_RE),
    ("주민등록번호 형식", _RRN_RE),
    ("이메일 주소", _EMAIL_RE),
    ("학교·학년·반 정보", _SCHOOL_CLASS_RE),
]


def detect_pii(text: str) -> list[str]:
    """입력 문자열에서 감지된 개인정보 유형 목록(중복 제거)을 반환한다."""
    if not text or not text.strip():
        return []
    found: list[str] = []
    for label, pattern in _RULES:
        if pattern.search(text):
            if label == "전화번호" and "휴대전화번호" in found:
                continue
            found.append(label)
    return found


def mask_pii(text: str) -> str:
    """개인정보 패턴을 마스킹 문자열로 치환한다(연구 안전 보조 유틸)."""
    masked = text
    masked = _RRN_RE.sub("[주민번호-보호됨]", masked)
    masked = _MOBILE_RE.sub("[전화번호-보호됨]", masked)
    masked = _LANDLINE_RE.sub("[전화번호-보호됨]", masked)
    masked = _EMAIL_RE.sub("[이메일-보호됨]", masked)
    masked = _SCHOOL_CLASS_RE.sub("[학교·반-보호됨]", masked)
    return masked


def format_pii_warning(found_types: list[str]) -> str:
    """학생이 이해하기 쉬운 개인정보 보호 경고 문구를 만든다."""
    joined = ", ".join(found_types)
    return (
        f"🔒 입력한 글에 개인정보로 보이는 내용(**{joined}**)이 포함되어 있어요. "
        "안전한 학습을 위해 개인정보를 지운 뒤 다시 저장하거나 보내 주세요."
    )
