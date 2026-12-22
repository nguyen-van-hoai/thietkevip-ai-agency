"""Google ADK Agent definitions & runner for A00 (Orchestrator) and A03 (Website Audit).

Loads cleanly with google-adk when installed. LLM calls require GEMINI_API_KEY
(configured via Secret Manager `gemini-api-key` in Cloud Run or local env var).
"""
from __future__ import annotations

import os
import uuid
from typing import Any

from .audit_bridge import AuditInputError, run_audit_auto, validate_public_url

DEFAULT_ADK_MODEL = "gemini-3.5-flash-lite"


def is_adk_llm_enabled() -> bool:
    """Return True when a Gemini API key is available for Google ADK LLM calls."""
    return bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())


def audit_website_tool(url: str, strategy: str = "mobile") -> dict[str, Any]:
    """Run an evidence-based single-page technical website audit via A03 engine.

    Respects robots.txt, measures HTML/SEO/mobile/contact signals, and includes
    PageSpeed Insights Core Web Vitals when PSI_API_KEY is configured. Never fabricates scores.
    """
    clean_url = validate_public_url(url)
    strat = strategy if strategy in ("mobile", "desktop") else "mobile"
    report = run_audit_auto(url=clean_url, strategy=strat)
    return {
        "audit_id": report["audit_id"],
        "final_url": report["final_url"],
        "http_status": report["http_status"],
        "scope": report.get("scope", "single_page"),
        "psi": report["psi"],
        "opportunity_score": report["opportunity_score"],
        "findings_count": len(report["findings"]),
        "findings": report["findings"],
        "report_markdown_path": (report.get("_files") or {}).get("markdown", ""),
    }


def build_adk_root_agent(model: str = DEFAULT_ADK_MODEL):
    """Construct the Google ADK multi-agent hierarchy (A00 -> A03)."""
    from google.adk.agents import Agent

    a03_audit_agent = Agent(
        name="a03_website_audit",
        model=model,
        description="Performs evidence-based technical website audits for Vietnamese SME prospects.",
        instruction=(
            "You are A03 Website Audit Agent for THIETKEVIP AI AGENCY. "
            "Always run audit_website_tool on the target URL. Never fabricate Lighthouse scores, "
            "traffic, or rankings. Distinguish measured results from expert judgments. "
            "Do not claim a full-site audit when only one page was checked."
        ),
        tools=[audit_website_tool],
    )

    a00_orchestrator = Agent(
        name="a00_orchestrator",
        model=model,
        description="CEO/Orchestrator coordinating THIETKEVIP AI AGENCY tasks and approval gates.",
        instruction=(
            "You are A00 Orchestrator Agent for THIETKEVIP AI AGENCY. "
            "Break Founder goals into structured tasks, delegate website audits to a03_website_audit, "
            "and strictly escalate sensitive actions (pricing commitments, outreach, production deploys, "
            "IAM changes, data deletion) for explicit Founder approval."
        ),
        sub_agents=[a03_audit_agent],
    )
    return a00_orchestrator


async def run_adk_reasoning(
    prompt: str,
    *,
    user_id: str = "founder",
    session_id: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Execute free-form LLM reasoning via Google ADK (a00_orchestrator -> a03_website_audit)."""
    clean_prompt = (prompt or "").strip()
    if not clean_prompt or "\x00" in clean_prompt:
        raise AuditInputError("Prompt must be a non-empty string without null bytes")
    if not is_adk_llm_enabled():
        raise RuntimeError("GEMINI_API_KEY is not configured")

    from google.adk.runners import InMemoryRunner
    from google.genai import types

    selected_model = (model or os.getenv("ADK_MODEL") or DEFAULT_ADK_MODEL).strip()
    app_name = "tkv_ai_agency"
    sid = (session_id or f"adk-{uuid.uuid4().hex[:12]}").strip()

    root_agent = build_adk_root_agent(model=selected_model)
    runner = InMemoryRunner(agent=root_agent, app_name=app_name)
    try:
        session = await runner.session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=sid,
        )
        content = types.Content(role="user", parts=[types.Part.from_text(text=clean_prompt)])

        agents_invoked: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        tool_responses: list[dict[str, Any]] = []
        response_chunks: list[str] = []
        last_author = root_agent.name

        async for event in runner.run_async(
            user_id=user_id,
            session_id=session.id,
            new_message=content,
        ):
            author = getattr(event, "author", None)
            if author:
                last_author = author
                if author != "user" and author not in agents_invoked:
                    agents_invoked.append(author)

            for fc in (event.get_function_calls() or []):
                tool_calls.append({
                    "agent": author or last_author,
                    "name": getattr(fc, "name", ""),
                    "args": dict(getattr(fc, "args", None) or {}),
                })

            for fr in (event.get_function_responses() or []):
                resp = getattr(fr, "response", None) or {}
                summary: dict[str, Any] = {
                    "agent": author or last_author,
                    "name": getattr(fr, "name", ""),
                }
                if isinstance(resp, dict):
                    for k in ("audit_id", "final_url", "http_status", "opportunity_score", "findings_count"):
                        if k in resp:
                            summary[k] = resp[k]
                    if isinstance(resp.get("psi"), dict):
                        psi = resp["psi"]
                        summary["psi_scores"] = psi.get("scores") if not psi.get("skipped") else None
                        summary["psi_metrics"] = psi.get("metricsText") if not psi.get("skipped") else psi.get("reason")
                tool_responses.append(summary)

            ev_content = getattr(event, "content", None)
            parts = getattr(ev_content, "parts", None) or []
            if author and author != "user":
                texts = [p.text.strip() for p in parts if getattr(p, "text", None) and p.text.strip()]
                if texts:
                    if hasattr(event, "is_final_response") and event.is_final_response():
                        response_chunks = texts
                    elif not response_chunks:
                        response_chunks = texts

        return {
            "status": "completed",
            "model": selected_model,
            "session_id": session.id,
            "agents_invoked": agents_invoked,
            "final_agent": last_author,
            "tool_calls": tool_calls,
            "tool_responses": tool_responses,
            "response": "\n\n".join(response_chunks),
        }
    finally:
        close_fn = getattr(runner, "close", None)
        if callable(close_fn):
            res = close_fn()
            if hasattr(res, "__await__"):
                await res
