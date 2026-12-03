import json
from pathlib import Path
import httpx
import jsonschema
from ..config import settings
from ..security import data_url

RESOURCES = Path(__file__).resolve().parents[2] / "resources"


class AIUnavailable(RuntimeError):
    pass


class AIResponseError(RuntimeError):
    pass


def load_prompt(name: str) -> str:
    return (RESOURCES / f"system_{name.lower()}.md").read_text(encoding="utf-8")


def load_schema(name: str) -> dict:
    return json.loads((RESOURCES / f"{name.lower()}_result.schema.json").read_text(encoding="utf-8"))


async def generate_structured(kind: str, payload: dict, attachments: list[tuple[str, bytes]] | None = None) -> tuple[dict, str]:
    if not settings.ai_configured:
        raise AIUnavailable("MODEL_UNAVAILABLE")
    schema = load_schema(kind)
    # The model cannot access repository paths mentioned in the prompt; send the
    # actual contract so required fields and enums are explicit in every request.
    system = load_prompt(kind) + "\n\n必须遵守的实际 JSON Schema：\n" + json.dumps(schema, ensure_ascii=False)
    text = json.dumps(payload, ensure_ascii=False)
    user_content = text
    if attachments:
        user_content = [{"type": "text", "text": text}]
        for mime, content in attachments[:3]:
            user_content.append({"type": "image_url", "image_url": {"url": data_url(mime, content)}})
    model = settings.ai_vision_model if attachments else settings.ai_model
    request_body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_content}],
        "response_format": {"type": "json_object"},
        # Use the provider-compatible default for current Kimi models.
        "temperature": 1 if model.lower().startswith("kimi-") else 0.2,
    }
    url = settings.ai_api_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            response = await client.post(url, headers={"Authorization": f"Bearer {settings.ai_api_key}"}, json=request_body)
    except httpx.HTTPError as exc:
        raise AIResponseError("MODEL_NETWORK_ERROR") from exc
    if response.status_code >= 400:
        raise AIResponseError(f"MODEL_HTTP_{response.status_code}")
    try:
        content = response.json()["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = content.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        result = json.loads(content)
        jsonschema.validate(result, schema)
    except (KeyError, IndexError, ValueError, jsonschema.ValidationError) as exc:
        raise AIResponseError("SCHEMA_VALIDATION_ERROR") from exc
    return result, model


async def search_tavily(query: str) -> list[dict]:
    if not settings.search_configured:
        return []
    body = {"query": query[:400], "max_results": settings.search_max_results,
            "search_depth": "basic", "include_answer": False}
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.post("https://api.tavily.com/search", json=body,
                                     headers={"Authorization": f"Bearer {settings.search_api_key}"})
    if response.status_code >= 400:
        return []
    results = []
    for item in response.json().get("results", [])[:settings.search_max_results]:
        url = item.get("url", "")
        if not url.startswith(("https://", "http://")):
            continue
        results.append({"url": url, "title": str(item.get("title") or "公开网页")[:500],
                        "publisher": url.split("/")[2] if "://" in url else None,
                        "excerpt": str(item.get("content") or "")[:4000],
                        "published_at": item.get("published_date")})
    return results
