import ipaddress
import re
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from backend.config import settings
from backend.llm import call_local_llm
from backend.name_rules import PROPER_NOUN_RULES, collect_latin_proper_nouns, protected_names_block


HTML_INPUT_CHARS = 20000


def fetch_news_html(url: str) -> dict:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("뉴스 URL은 http 또는 https 형식이어야 합니다.")
    _reject_private_host(parsed.hostname)
    raw_html = _fetch_with_trafilatura(url)

    if len(_strip_tags(raw_html)) < 300:
        raise ValueError("뉴스 HTML을 충분히 가져오지 못했습니다. 본문을 직접 붙여넣어 주세요.")
    return {
        "html": raw_html[:HTML_INPUT_CHARS],
        "host": parsed.netloc,
        "url": url,
    }


def _fetch_with_trafilatura(url: str) -> str:
    try:
        import trafilatura
    except ImportError as exc:
        raise RuntimeError(
            "뉴스 본문 추출 라이브러리 trafilatura가 설치되어 있지 않습니다. "
            "pip install -r requirements.txt 를 실행해 주세요."
        ) from exc

    html = trafilatura.fetch_url(url)
    if not html:
        raise ValueError("뉴스 HTML을 가져오지 못했습니다. 본문을 직접 붙여넣어 주세요.")
    return html


def create_curated_news_document(url: str) -> dict:
    fetched = fetch_news_html(url)
    curated_content = _summarize_html_for_pipeline(fetched)
    title = _title_from_markdown(curated_content) or fetched["host"]
    local_path = _save_article_file(_make_filename(title, fetched["host"]), curated_content)
    return {
        "filename": local_path.name,
        "title": title,
        "content": curated_content,
        "url": fetched["url"],
        "local_path": str(local_path),
    }


def _summarize_html_for_pipeline(fetched: dict) -> str:
    protected_names = collect_latin_proper_nouns(_strip_tags(fetched["html"]))
    prompt = f"""
다음 뉴스 페이지 HTML에서 실제 기사 제목과 본문을 찾아 mini-MiroFish 지식 그래프와 사회 시뮬레이션에 쓰기 좋은 한국어 Markdown 문서로 정리해라.

조건:
- 원문이 영어이거나 다른 언어여도 반드시 한국어로 작성한다.
- {PROPER_NOUN_RULES}
- 기사에 없는 내용을 만들어내지 않는다.
- 메뉴, 광고, 추천 기사, 쿠키 안내, 스크립트, 푸터는 무시하고 실제 기사 제목과 본문만 사용한다.
- 주요 행위자, 각 행위자의 입장, 사건의 원인과 쟁점, 갈등축, 근거가 되는 사실을 우선한다.
- 추후 엔티티/관계 추출에 유리하도록 구체적인 주어와 목적어를 유지한다.
- Markdown만 출력하고 code fence나 설명문은 출력하지 마라.

출력 형식:
# 기사 정리: ...

Source URL: ...

## 핵심 요약
- ...

## 주요 행위자와 입장
- **행위자명**: ...

## 주요 사건과 근거
- ...

## 시뮬레이션 쟁점
- ...

## 원문에서 중요한 문장 요약
- ...

기사 URL:
{fetched["url"]}

{protected_names_block(protected_names)}

HTML:
{fetched["html"]}
""".strip()
    markdown = call_local_llm(prompt, temperature=0.2)
    cleaned = markdown.strip()
    if not cleaned.startswith("#"):
        cleaned = f"# 기사 정리\n\n{cleaned}"
    if "Source URL:" not in cleaned:
        cleaned = f"{cleaned}\n\nSource URL: {fetched['url']}"
    return cleaned


def _title_from_markdown(markdown: str) -> Optional[str]:
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            title = stripped.lstrip("#").strip()
            title = re.sub(r"^기사\s*정리\s*:\s*", "", title).strip()
            if title:
                return title
    return None


def _save_article_file(filename: str, content: str) -> Path:
    output_dir = Path(settings.upload_dir) / "url"
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    stem = Path(filename).stem[:80] or "news"
    safe_stem = re.sub(r"[\\/:*?\"<>|]+", " ", stem)
    safe_stem = _normalize_space(safe_stem) or "news"
    output_path = output_dir / f"{timestamp}-{safe_stem}.md"
    output_path.write_text(content, encoding="utf-8")
    return output_path


def _reject_private_host(hostname: Optional[str]) -> None:
    if not hostname:
        raise ValueError("URL의 호스트를 확인할 수 없습니다.")

    try:
        addresses = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise ValueError("URL의 호스트를 찾을 수 없습니다.") from exc

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast:
            raise ValueError("내부 네트워크나 localhost URL은 사용할 수 없습니다.")


def _make_filename(title: str, host: str) -> str:
    safe_title = re.sub(r"[\\/:*?\"<>|]+", " ", title)
    safe_title = _normalize_space(safe_title)[:80] or host
    return f"{safe_title}.md"


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


def _normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
