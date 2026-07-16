"""
IW-18 Autocomplete — Google/Bing Autocomplete Suggestions
Iron Warrior #18 — Keyword research, SEO.
Aucun dédié sur RapidAPI.
"""
from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import sys
sys.path.insert(0, '/home/user/iron_warriors/shared')
from base import create_app, get_timestamp, measure_latency
import time
import httpx
import json

app = create_app("IW-18 Autocomplete", "Google/Bing autocomplete suggestions — keyword research")

class Suggestion(BaseModel):
    keyword: str
    suggestion: str
    source: str

class AutocompleteResponse(BaseModel):
    query: str
    engine: str
    suggestions: List[Suggestion]
    timestamp: str
    latency_ms: int

@app.get("/suggest", response_model=AutocompleteResponse)
async def autocomplete(
    q: str = Query(..., description="Partial search query"),
    engine: str = Query("google", description="google or bing"),
    gl: str = Query("us"),
    hl: str = Query("en"),
):
    start = time.time()
    suggestions = []

    if engine == "google":
        # Google Suggest API
        url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={q}&gl={gl}&hl={hl}"
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url)
                data = json.loads(resp.text)
                for s in data[1]:
                    suggestions.append(Suggestion(keyword=q, suggestion=s, source="google"))
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Google suggest failed: {e}")

    elif engine == "bing":
        # Bing Autosuggest API
        url = f"https://www.bing.com/AS/Suggestions?q={q}&mkt=en-US"
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url)
                # Parse JSONP-like response
                text = resp.text
                import re
                matches = re.findall(r'"Text":"([^"]+)"', text)
                for s in matches:
                    suggestions.append(Suggestion(keyword=q, suggestion=s, source="bing"))
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Bing suggest failed: {e}")

    else:
        raise HTTPException(status_code=400, detail="Engine must be 'google' or 'bing'")

    return AutocompleteResponse(
        query=q, engine=engine, suggestions=suggestions,
        timestamp=get_timestamp(), latency_ms=measure_latency(start),
    )

@app.get("/suggest/both", response_model=AutocompleteResponse)
async def autocomplete_both(
    q: str = Query(..., description="Partial search query"),
):
    """Get suggestions from both Google and Bing."""
    start = time.time()
    import asyncio
    google_task = autocomplete(q=q, engine="google")
    bing_task = autocomplete(q=q, engine="bing")
    g_result, b_result = await asyncio.gather(google_task, bing_task, return_exceptions=True)
    all_suggestions = []
    if not isinstance(g_result, Exception):
        all_suggestions.extend(g_result.suggestions)
    if not isinstance(b_result, Exception):
        all_suggestions.extend(b_result.suggestions)
    return AutocompleteResponse(
        query=q, engine="both", suggestions=all_suggestions,
        timestamp=get_timestamp(), latency_ms=measure_latency(start),
    )
