"""Google ADK Agent definitions for A00 (Orchestrator) and A03 (Website Audit).

Loads cleanly with google-adk when installed. LLM calls require GEMINI_API_KEY
(configured via Secret Manager in Cloud Run or local environment variable).
"""
from __future__ import annotations

from typing import Any
from .audit_bridge import run_node_audit


def audit_website_tool(url: str, strategy: str = "mobile") -> dict[str, Any]:
    """Run an evidence-based single-page technical website audit via A03 engine.

    Respects robots.txt, measures HTML/SEO/mobile/contact signals, and includes
    PageSpeed Insights Core Web Vitals when PSI_API_KEY is configured. Never fabricates scores.
    """
    report = run_node_audit(url=url, strategy=strategy)
    return {
        "audit_id": report["audit_id"],
        "final_url": report["final_url"],
        "http_status": report["http_status"],
        "psi": report["psi"],
        "opportunity_score": report["opportunity_score"],
        "findings_count": len(report["findings"]),
        "findings": report["findings"],
        "report_markdown_path": report["_files"]["markdown"],
    }


def build_adk_root_agent(model: str = "gemini-2.5-flash"):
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
