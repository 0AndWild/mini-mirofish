import json
import re
from typing import Any, Dict, Optional

import requests

from backend.config import settings
from backend.name_rules import PROPER_NOUN_RULES


LM_STUDIO_CONNECTION_ERROR = (
    "LM Studio 서버에 연결할 수 없습니다. 먼저 LM Studio에서 Local Server를 시작했는지 확인하세요."
)


def call_local_llm(
    prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.2,
    json_mode: bool = False,
    max_tokens: Optional[int] = None,
) -> str:
    url = _chat_completions_url(settings.lm_studio_base_url)
    user_prompt = _with_no_think(prompt)
    payload = {
        "model": model or settings.lm_studio_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a precise local assistant. Follow the user's output format exactly. "
                    "Do not output analysis, reasoning, thinking process, markdown, or code fences. "
                    "Preserve Latin-script proper nouns exactly as provided by the user. "
                    "Do not transliterate person, company, product, organization, service, or place names."
                ),
            },
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "temperature": temperature,
        "max_tokens": max_tokens or settings.llm_max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
        "enable_thinking": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        response = _post_chat_completion(url, payload)
    except requests.HTTPError as exc:
        if json_mode and _should_retry_without_json_mode(exc):
            retry_payload = dict(payload)
            retry_payload.pop("response_format", None)
            try:
                response = _post_chat_completion(url, retry_payload)
            except requests.ConnectionError as retry_exc:
                raise RuntimeError(LM_STUDIO_CONNECTION_ERROR) from retry_exc
            except requests.Timeout as retry_exc:
                raise RuntimeError("LM Studio 응답 시간이 초과되었습니다. 모델 또는 문서 길이를 확인하세요.") from retry_exc
            except requests.RequestException as retry_exc:
                raise RuntimeError(f"LM Studio 호출에 실패했습니다: {_format_request_error(retry_exc)}") from retry_exc
        else:
            raise RuntimeError(f"LM Studio 호출에 실패했습니다: {_format_request_error(exc)}") from exc
    except requests.ConnectionError as exc:
        raise RuntimeError(LM_STUDIO_CONNECTION_ERROR) from exc
    except requests.Timeout as exc:
        raise RuntimeError("LM Studio 응답 시간이 초과되었습니다. 모델 또는 문서 길이를 확인하세요.") from exc
    except requests.RequestException as exc:
        raise RuntimeError(f"LM Studio 호출에 실패했습니다: {_format_request_error(exc)}") from exc

    data = response.json()
    try:
        choice = data["choices"][0]
        message = choice["message"]
        content = str(message.get("content") or "").strip()
        if not content and message.get("reasoning_content"):
            finish_reason = choice.get("finish_reason")
            usage = data.get("usage", {})
            reasoning_tokens = (
                usage.get("completion_tokens_details", {}).get("reasoning_tokens")
                if isinstance(usage, dict)
                else None
            )
            raise RuntimeError(
                "LM Studio가 최종 content 없이 reasoning_content만 반환했습니다. "
                f"finish_reason={finish_reason}, reasoning_tokens={reasoning_tokens}. "
                "LM Studio에서 thinking/reasoning을 끄거나 Context Length와 max tokens를 늘려주세요."
            )
        return content
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"LM Studio 응답 형식이 예상과 다릅니다: {data}") from exc


def call_local_llm_json(
    prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.1,
) -> Dict[str, Any]:
    raw = call_local_llm(
        prompt=prompt,
        model=model,
        temperature=temperature,
        json_mode=True,
    )
    parsed = _try_parse_json_object(raw)
    if parsed is not None:
        return parsed

    retry_raw = call_local_llm(
        prompt=_json_retry_prompt(prompt),
        model=model,
        temperature=0.0,
        json_mode=False,
    )
    parsed = _try_parse_json_object(retry_raw)
    if parsed is not None:
        return parsed

    raw = retry_raw or raw

    preview = raw[:1200].replace("\n", " ")
    if not preview:
        raise ValueError(
            "LLM이 최종 content를 비워서 JSON을 받을 수 없습니다. "
            "LM Studio에서 모델의 thinking/reasoning을 끄거나 Context Length를 8192 이상으로 늘린 뒤 다시 시도하세요."
        )
    if raw.lstrip().startswith("{") and not raw.rstrip().endswith("}"):
        raise ValueError(
            "LLM 응답이 JSON으로 시작했지만 끝까지 완성되지 않았습니다. "
            "LM Studio의 context/max tokens를 늘리거나 문서/agent 수를 줄여 다시 실행하세요. "
            f"raw response: {preview}"
        )
    raise ValueError(f"LLM 응답을 JSON object로 파싱할 수 없습니다. raw response: {preview}")


def _try_parse_json_object(raw: str) -> Optional[Dict[str, Any]]:
    cleaned = _strip_code_fences(raw)
    cleaned = _strip_thinking_text(cleaned)
    for candidate in (cleaned, _extract_first_json_object(cleaned)):
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _strip_thinking_text(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    if text.lower().startswith("thinking process:"):
        json_candidate = _extract_first_json_object(text)
        return json_candidate or ""
    return text


def _json_retry_prompt(prompt: str) -> str:
    return f"""
아래 작업을 다시 수행해라.

매우 중요한 출력 규칙:
- 첫 글자는 반드시 {{ 이고 마지막 글자는 반드시 }} 여야 한다.
- JSON object 하나만 출력한다.
- 생각 과정, 분석, 설명, markdown, code fence, 접두사, 접미사를 절대 출력하지 않는다.
- JSON 문자열 값은 필요한 경우 한국어로 작성한다.
- {PROPER_NOUN_RULES}
- 절대 빈 JSON을 출력하지 않는다. 원문에서 찾은 핵심 항목만 간결하게 채워라.

작업:
{prompt}
""".strip()


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _chat_completions_url(base_url: str) -> str:
    normalized = base_url.rstrip("/")
    if normalized.endswith("/chat/completions"):
        return normalized
    return f"{normalized}/chat/completions"


def _post_chat_completion(url: str, payload: Dict[str, Any]) -> requests.Response:
    response = requests.post(url, json=payload, timeout=settings.llm_timeout_seconds)
    response.raise_for_status()
    return response


def _should_retry_without_json_mode(exc: requests.HTTPError) -> bool:
    response = exc.response
    if response is None or response.status_code != 400:
        return False
    body = response.text.lower()
    return (
        "response_format" in body
        or "json_object" in body
        or "json mode" in body
        or "bad request" in body
    )


def _format_request_error(exc: requests.RequestException) -> str:
    response = getattr(exc, "response", None)
    if response is None:
        return str(exc)

    body = response.text.strip()
    if len(body) > 500:
        body = body[:500] + "..."
    if body:
        return f"{exc} - response body: {body}"
    return str(exc)


def _with_no_think(prompt: str) -> str:
    if not settings.llm_disable_thinking:
        return prompt
    return "/no_think\n\n" + prompt + "\n\n/no_think\n최종 답변만 출력한다."


def _extract_first_json_object(text: str) -> Optional[str]:
    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None
