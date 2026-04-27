import re
from typing import Iterable, List


DISALLOWED_CJK_RE = re.compile(
    r"[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]"
)

LATIN_NAME_RE = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9&'.-]+|[A-Z]{2,})"
    r"(?:\s+(?:[A-Z][A-Za-z0-9&'.-]+|[A-Z]{2,}))*\b"
)

LATIN_NAME_STOPWORDS = {
    "A",
    "AI",
    "API",
    "CEO",
    "CFO",
    "CNN",
    "CTO",
    "EU",
    "HTML",
    "HTTP",
    "HTTPS",
    "JSON",
    "LLM",
    "Markdown",
    "Source URL",
    "URL",
}

PROPER_NOUN_RULES = """
고유명사 표기 공통 규칙:
- 사람, 회사, 제품, 기관, 서비스, 장소 같은 고유명사가 원문에 영어/라틴 문자로 나오면 절대 번역하거나 음역하지 말고 원문 그대로 쓴다.
- 보존해야 할 고유명사 표기 목록에 있는 이름은 모든 출력 필드와 본문에서 그대로 사용한다.
- 영어/라틴 문자 이름을 한글로 바꾸지 않는다. 예: "John Ternus"는 "John Ternus"로 쓴다.
- 한국어 일반 명사는 한글로만 쓴다.
- 일본어 가나(ひらがな/カタカナ) 또는 중국식 한자를 섞어 쓰지 않는다. 예: "존 테르ヌ스", "AI 규制安" 금지.
""".strip()


def collect_latin_proper_nouns(text: str, limit: int = 60) -> List[str]:
    names = []
    seen = set()
    for match in LATIN_NAME_RE.finditer(text or ""):
        name = _clean_name(match.group(0))
        if not _is_useful_latin_name(name) or name in seen:
            continue
        seen.add(name)
        names.append(name)
        if len(names) >= limit:
            break
    return names


def merge_protected_names(*groups: Iterable[str], limit: int = 80) -> List[str]:
    names = []
    seen = set()
    for group in groups:
        for value in group:
            name = _clean_name(str(value or ""))
            if not name or name in seen:
                continue
            seen.add(name)
            names.append(name)
            if len(names) >= limit:
                return names
    return names


def protected_names_block(names: Iterable[str]) -> str:
    merged = merge_protected_names(names)
    if not merged:
        return "보존해야 할 고유명사 표기: []"
    joined = "\n".join(f"- {name}" for name in merged)
    return f"보존해야 할 고유명사 표기:\n{joined}"


def contains_disallowed_cjk(value: str) -> bool:
    return bool(DISALLOWED_CJK_RE.search(value or ""))


def _clean_name(value: str) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    return value.strip(".,:;!?()[]{}\"'")


def _is_useful_latin_name(name: str) -> bool:
    if not name or name in LATIN_NAME_STOPWORDS:
        return False
    if len(name) < 3:
        return False
    if name.isupper() and len(name) <= 3:
        return False
    if name.lower().startswith(("http", "www")):
        return False
    return True
