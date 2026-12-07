"""AI-assisted search and source-grounded summaries for Arcana."""
from __future__ import annotations

import asyncio
import html
import json
import re
import urllib.parse
import urllib.request
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/ai", tags=["ai"])
_runtime: dict[str, Any] = {"assistant": None, "settings": None, "save_settings": None}


def bind_runtime(assistant: Any, settings: dict[str, Any], save_settings: Any) -> None:
    _runtime.update(assistant=assistant, settings=settings, save_settings=save_settings)


class SummaryRequest(BaseModel):
    items: list[dict[str, str]] = Field(default_factory=list, max_length=12)
    kind: str = "search"


class ModelRequest(BaseModel):
    model: str = Field(min_length=3, max_length=100)
    fallback_models: list[str] = Field(default_factory=list, max_length=3)
    routing_mode: str = "auto"


def _provider():
    assistant = _runtime.get("assistant")
    if assistant is None:
        raise HTTPException(503, "AI provider is not configured. Add your Gemini API key and restart Arcana.")
    return assistant.provider


def _clean_items(items: list[dict[str, str]]) -> list[dict[str, str]]:
    clean = []
    for item in items[:12]:
        title = str(item.get("title", "")).strip()[:300]
        link = str(item.get("link", "")).strip()[:1000]
        snippet = str(item.get("snippet", item.get("summary", ""))).strip()[:1200]
        source = str(item.get("source", "")).strip()[:120]
        if title and link.startswith(("https://", "http://")):
            clean.append({"title": title, "link": link, "snippet": snippet, "source": source})
    return clean


@router.get("/models")
async def available_models() -> dict[str, Any]:
    provider = _provider()
    settings = _runtime.get("settings") or {}
    return {
        "provider": "Google Gemini",
        "selected": getattr(provider, "model_name", ""),
        "fallback_models": list(getattr(provider, "fallback_models", [])),
        "routing_mode": getattr(provider, "routing_mode", "auto"),
        "configured": True,
        "note": "Model availability depends on your API key, region and current Google AI Studio access."
    }


@router.post("/model")
async def choose_model(request: ModelRequest) -> dict[str, Any]:
    provider = _provider()
    model = request.model.strip()
    if not model:
        raise HTTPException(400, "Enter a model ID.")
    fallbacks = []
    for candidate in request.fallback_models:
        candidate = candidate.strip()
        if candidate and candidate != model and candidate not in fallbacks:
            fallbacks.append(candidate)
    if request.routing_mode not in ("auto", "primary"):
        raise HTTPException(400, "Routing mode must be auto or primary.")
    provider.model_name = model
    provider.fallback_models = fallbacks
    provider.routing_mode = request.routing_mode
    settings = _runtime.get("settings")
    if isinstance(settings, dict):
        settings["model_name"] = model
        settings["fallback_models"] = fallbacks
        settings["routing_mode"] = request.routing_mode
        save = _runtime.get("save_settings")
        if callable(save):
            save()
    return {"success": True, "selected": model, "fallback_models": fallbacks}


@router.post("/summarize")
async def summarize(request: SummaryRequest) -> dict[str, Any]:
    items = _clean_items(request.items)
    if not items:
        raise HTTPException(400, "There are no usable sources to summarize.")
    if request.kind not in ("search", "news"):
        raise HTTPException(400, "Summary kind must be search or news.")
    source_text = "\n".join(
        f"[{i}] {item['title']} | {item['source']} | {item['snippet']} | URL: {item['link']}"
        for i, item in enumerate(items, 1)
    )
    prompt = (
        "Create a concise, neutral briefing using ONLY the source details below. "
        "Do not add outside facts or infer details missing from snippets. "
        "Cite claims with the exact source numbers like [1] and [2]. "
        "If sources disagree or the snippets are too thin, say so. "
        "End with a short 'What to verify' note. "
        f"Content type: {request.kind}.\n\nSources:\n{source_text}"
    )
    try:
        provider = _provider()
        summary = await asyncio.to_thread(provider.reply, prompt, [], [])
        return {
            "summary": summary,
            "sources": [{"number": i, "title": item["title"], "source": item["source"], "url": item["link"]} for i, item in enumerate(items, 1)],
            "limitation": "This briefing is grounded in search-result snippets and headlines, not full article text."
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "AI summary failed: " + str(exc)) from exc


@router.get("/search")
async def ai_search(q: str) -> dict[str, Any]:
    query = q.strip()
    if not query or len(query) > 180:
        raise HTTPException(400, "Enter a search up to 180 characters.")
    try:
        url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
        def download_page() -> str:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ArcanaDesktop/0.4"})
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.read(1_500_000).decode("utf-8", "replace")
        page = await asyncio.to_thread(download_page)
        links = re.findall(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.I | re.S)
        snippets = re.findall(r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>', page, re.I | re.S)
        clean = lambda value: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value)).strip()
        items = []
        for index, (link, title) in enumerate(links[:10]):
            actual = html.unescape(urllib.parse.unquote(link))
            if actual.startswith("//"):
                actual = "https:" + actual
            redirect = re.search(r"uddg=([^&]+)", actual)
            if redirect:
                actual = urllib.parse.unquote(redirect.group(1))
            if not actual.startswith(("https://", "http://")):
                continue
            items.append({
                "title": html.unescape(clean(title)),
                "link": actual,
                "snippet": html.unescape(clean(snippets[index])) if index < len(snippets) else "",
                "source": urllib.parse.urlparse(actual).netloc
            })
        if not items:
            raise HTTPException(502, "The search provider returned no readable results.")
        result = await summarize(SummaryRequest(items=items[:8], kind="search"))
        return {"query": query, "results": items, "summary": result["summary"], "sources": result["sources"], "limitation": result["limitation"]}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "AI search unavailable: " + str(exc)) from exc
