"""Pluggable state store (In-memory / Local JSON file; ready for Firestore in Phase 2)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from .models import ApprovalRecord, TaskRecord


class StateStore:
    backend_name: str = "memory"

    def __init__(self, json_path: Path | None = None) -> None:
        self._json_path = json_path
        if json_path is not None:
            self.backend_name = "json_file"
        self.tasks: dict[str, TaskRecord] = {}
        self.idempotency_index: dict[str, str] = {}
        self.approvals: dict[str, ApprovalRecord] = {}
        self.audits: dict[str, dict[str, Any]] = {}
        self.system_events: list[dict[str, Any]] = []
        if json_path and json_path.exists():
            self._load()

    def _load(self) -> None:
        assert self._json_path is not None
        raw = json.loads(self._json_path.read_text(encoding="utf-8"))
        self.tasks = {k: TaskRecord(**v) for k, v in raw.get("tasks", {}).items()}
        self.idempotency_index = dict(raw.get("idempotency_index", {}))
        self.approvals = {k: ApprovalRecord(**v) for k, v in raw.get("approvals", {}).items()}
        self.audits = dict(raw.get("audits", {}))
        self.system_events = list(raw.get("system_events", []))

    def save(self) -> None:
        if self._json_path is None:
            return
        self._json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "tasks": {k: v.model_dump() for k, v in self.tasks.items()},
            "idempotency_index": self.idempotency_index,
            "approvals": {k: v.model_dump() for k, v in self.approvals.items()},
            "audits": self.audits,
            "system_events": self.system_events[-1000:],
        }
        tmp = self._json_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._json_path)
