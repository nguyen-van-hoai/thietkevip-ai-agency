"""Workspace CLI bridge for WF04: Google Docs proposal creation, Drive filing, and Gmail draft-only."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

PROPOSALS_DRIVE_FOLDER_ID = "1D-OBs1Am100oyP-G0N8xARvkRM780C4t"


def _run_with_retry(cmd: list[str], timeout: int = 90, attempts: int = 3) -> subprocess.CompletedProcess[str]:
    last_proc: subprocess.CompletedProcess[str] | None = None
    for i in range(1, attempts + 1):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        last_proc = proc
        if proc.returncode == 0:
            return proc
        err = (proc.stderr or proc.stdout or "").lower()
        if "rate_limit" in err or "ratelimitexceeded" in err or "429" in err:
            time.sleep(2 * i)
            continue
        break
    assert last_proc is not None
    raise RuntimeError(f"Command failed ({last_proc.returncode}): {(last_proc.stderr or last_proc.stdout).strip()}")


def create_proposal_google_doc(
    title: str,
    markdown_body: str,
    folder_id: str = PROPOSALS_DRIVE_FOLDER_ID,
) -> dict[str, str]:
    gdocs = shutil.which("gdocs") or "gdocs"
    gdrive = shutil.which("gdrive") or "gdrive"
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tmp:
        tmp.write(markdown_body)
        tmp_path = Path(tmp.name)
    try:
        proc = _run_with_retry(
            [gdocs, "mutate", "import-md", str(tmp_path), "--title", title, "--auto-fit-tables"],
            timeout=90,
        )
        out = proc.stdout + "\n" + proc.stderr
        m_id = re.search(r"\(ID:\s*([A-Za-z0-9_-]+)\)", out)
        m_link = re.search(r"Link:\s*(https://docs\.google\.com/document/d/\S+)", out)
        if not m_id:
            raise RuntimeError(f"Could not parse created Doc ID from gdocs output: {out.strip()}")
        doc_id = m_id.group(1)
        doc_url = m_link.group(1) if m_link else f"https://docs.google.com/document/d/{doc_id}/edit"
        if folder_id:
            _run_with_retry([gdrive, "mutate", "mv", doc_id, folder_id], timeout=45)
        return {"doc_id": doc_id, "doc_url": doc_url, "folder_id": folder_id}
    finally:
        tmp_path.unlink(missing_ok=True)


def create_proposal_gmail_draft(
    to_email: str,
    subject: str,
    markdown_body: str,
) -> dict[str, str]:
    """Create a Gmail DRAFT ONLY (never sends — enforces Master Plan §9)."""
    gmail = shutil.which("gmail") or "gmail"
    # Sanitize Windows cmd.exe special chars in subject just in case (.cmd shim)
    safe_subject = subject.replace('"', "'").replace("%", "%%")
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tmp:
        tmp.write(markdown_body)
        tmp_path = Path(tmp.name)
    try:
        proc = _run_with_retry(
            [gmail, "mutate", "create-draft", "--to", to_email, "--subject", safe_subject, "--md", "--body-file", str(tmp_path)],
            timeout=60,
        )
        out = proc.stdout + "\n" + proc.stderr
        m_id = re.search(r"ID=([A-Za-z0-9_-]+)", out)
        if not m_id:
            raise RuntimeError(f"Could not parse Gmail draft ID: {out.strip()}")
        return {"draft_id": m_id.group(1), "to": to_email, "subject": safe_subject}
    finally:
        tmp_path.unlink(missing_ok=True)


def publish_workspace_artifacts(
    title: str,
    proposal_markdown: str,
    email_to: str,
    email_subject: str,
    email_markdown: str,
    folder_id: str = PROPOSALS_DRIVE_FOLDER_ID,
) -> dict[str, Any]:
    doc = create_proposal_google_doc(title=title, markdown_body=proposal_markdown, folder_id=folder_id)
    email_with_link = email_markdown.replace("{{PROPOSAL_DOC_URL}}", doc["doc_url"])
    draft = create_proposal_gmail_draft(to_email=email_to, subject=email_subject, markdown_body=email_with_link)
    return {"doc_id": doc["doc_id"], "doc_url": doc["doc_url"], "draft_id": draft["draft_id"], "draft_to": draft["to"]}
