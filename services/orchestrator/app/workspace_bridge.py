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
CLIENT_PROJECTS_DRIVE_FOLDER_ID = "1THUuergpts3Vs5WTv3B5Qcql8-r8af1o"
STANDARD_PROJECT_SUBFOLDERS = (
    "01_Brief_and_Contract",
    "02_Audit_and_Research",
    "03_UX_UI_Design",
    "04_Development_Staging",
    "05_QA_and_Handover",
)


def is_workspace_cli_available() -> bool:
    """Return True only when local Antigravity Google Workspace CLIs (gdrive & gdocs) are installed."""
    return bool(shutil.which("gdrive") and shutil.which("gdocs"))


def _list_folder_children(folder_id: str) -> dict[str, str]:
    gdrive = shutil.which("gdrive") or "gdrive"
    proc = _run_with_retry([gdrive, "readonly", "ls", folder_id, "--max", "100", "--json"], timeout=45, attempts=5)
    import json
    try:
        items = json.loads(proc.stdout)
    except Exception:
        return {}
    out: dict[str, str] = {}
    if isinstance(items, list):
        for it in items:
            if isinstance(it, dict) and it.get("name") and it.get("id"):
                out[str(it["name"])] = str(it["id"])
    return out


def create_project_drive_workspace(
    folder_name: str,
    parent_id: str = CLIENT_PROJECTS_DRIVE_FOLDER_ID,
) -> dict[str, Any]:
    """Idempotently create standard 5-folder client project workspace under 04_CLIENT_PROJECTS/."""
    gdrive = shutil.which("gdrive") or "gdrive"
    existing_root = _list_folder_children(parent_id)
    if folder_name in existing_root:
        root_id = existing_root[folder_name]
    else:
        proc = _run_with_retry([gdrive, "mutate", "mkdir", folder_name, "--parent", parent_id], timeout=45, attempts=6)
        m = re.search(r"ID:\s*([A-Za-z0-9_-]+)", proc.stdout + "\n" + proc.stderr)
        if not m:
            raise RuntimeError(f"Could not parse project folder ID: {proc.stdout}")
        root_id = m.group(1)

    existing_subs = _list_folder_children(root_id)
    subfolders: dict[str, str] = {}
    for sub in STANDARD_PROJECT_SUBFOLDERS:
        if sub in existing_subs:
            subfolders[sub] = existing_subs[sub]
            continue
        time.sleep(1.0)
        sp = _run_with_retry([gdrive, "mutate", "mkdir", sub, "--parent", root_id], timeout=45, attempts=6)
        sm = re.search(r"ID:\s*([A-Za-z0-9_-]+)", sp.stdout + "\n" + sp.stderr)
        if sm:
            subfolders[sub] = sm.group(1)
    return {
        "root_id": root_id,
        "root_url": f"https://drive.google.com/drive/folders/{root_id}",
        "subfolders": subfolders,
    }


def _run_with_retry(cmd: list[str], timeout: int = 90, attempts: int = 5) -> subprocess.CompletedProcess[str]:
    last_proc: subprocess.CompletedProcess[str] | None = None
    for i in range(1, attempts + 1):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        last_proc = proc
        if proc.returncode == 0:
            return proc
        err = (proc.stderr or proc.stdout or "").lower()
        if "rate_limit" in err or "ratelimitexceeded" in err or "429" in err:
            time.sleep(3 * i)
            continue
        break
    assert last_proc is not None
    raise RuntimeError(f"Command failed ({last_proc.returncode}): {(last_proc.stderr or last_proc.stdout).strip()}")


def _insert_doc_images(doc_id: str, images_after: list[dict[str, str]] | None) -> None:
    if not images_after:
        return
    gdocs = shutil.which("gdocs") or "gdocs"
    for spec in images_after:
        img_path = spec.get("path")
        if not img_path or not Path(img_path).exists():
            continue
        cmd = [gdocs, "mutate", "insert-image-from-file", doc_id, str(img_path)]
        if spec.get("after"):
            cmd.extend(["--after", str(spec["after"])])
        time.sleep(0.8)
        _run_with_retry(cmd, timeout=90)


def create_proposal_google_doc(
    title: str,
    markdown_body: str,
    folder_id: str = PROPOSALS_DRIVE_FOLDER_ID,
    batch_ops: list[dict[str, Any]] | None = None,
    images_after: list[dict[str, str]] | None = None,
) -> dict[str, str]:
    import json

    gdocs = shutil.which("gdocs") or "gdocs"
    gdrive = shutil.which("gdrive") or "gdrive"
    if batch_ops:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(batch_ops, tmp, ensure_ascii=False)
            tmp_path = Path(tmp.name)
        try:
            proc = _run_with_retry([gdocs, "mutate", "create", "--title", title], timeout=60)
            out = proc.stdout + "\n" + proc.stderr
            m_id = re.search(r"\(ID:\s*([A-Za-z0-9_-]+)\)", out) or re.search(r"/document/d/([A-Za-z0-9_-]+)", out)
            m_link = re.search(r"Link:\s*(https://docs\.google\.com/document/d/\S+)", out)
            if not m_id:
                raise RuntimeError(f"Could not parse created Doc ID from gdocs output: {out.strip()}")
            doc_id = m_id.group(1)
            doc_url = m_link.group(1) if m_link else f"https://docs.google.com/document/d/{doc_id}/edit"
            _run_with_retry([gdocs, "mutate", "batch", doc_id, "-f", str(tmp_path)], timeout=90)
            _run_with_retry([gdocs, "mutate", "auto-fit-tables", doc_id, "--target-width", "468"], timeout=60)
            _insert_doc_images(doc_id, images_after)
            if folder_id:
                _run_with_retry([gdrive, "mutate", "mv", doc_id, folder_id], timeout=45)
            return {"doc_id": doc_id, "doc_url": doc_url, "folder_id": folder_id}
        finally:
            tmp_path.unlink(missing_ok=True)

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


def update_styled_google_doc(
    doc_id: str,
    batch_ops: list[dict[str, Any]],
    images_after: list[dict[str, str]] | None = None,
) -> dict[str, str]:
    """Replace an existing Google Doc's content with styled batch operations, auto-fit tables, and optional visuals."""
    import json

    gdocs = shutil.which("gdocs") or "gdocs"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(batch_ops, tmp, ensure_ascii=False)
        tmp_path = Path(tmp.name)
    try:
        _run_with_retry([gdocs, "mutate", "batch", doc_id, "--replace-all", "-f", str(tmp_path)], timeout=90)
        _run_with_retry([gdocs, "mutate", "auto-fit-tables", doc_id, "--target-width", "468"], timeout=60)
        _insert_doc_images(doc_id, images_after)
        return {"doc_id": doc_id, "doc_url": f"https://docs.google.com/document/d/{doc_id}/edit"}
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
    doc_batch_ops: list[dict[str, Any]] | None = None,
    doc_images_after: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    doc = create_proposal_google_doc(
        title=title,
        markdown_body=proposal_markdown,
        folder_id=folder_id,
        batch_ops=doc_batch_ops,
        images_after=doc_images_after,
    )
    email_with_link = email_markdown.replace("{{PROPOSAL_DOC_URL}}", doc["doc_url"])
    draft = create_proposal_gmail_draft(to_email=email_to, subject=email_subject, markdown_body=email_with_link)
    return {"doc_id": doc["doc_id"], "doc_url": doc["doc_url"], "draft_id": draft["draft_id"], "draft_to": draft["to"]}
