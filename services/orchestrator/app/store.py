"""Pluggable state store: Memory/JSON file (local tests) and Firestore Native (GCP)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .models import ApprovalRecord, TaskRecord


def task_id_for_key(idempotency_key: str) -> str:
    return f"TASK-{hashlib.sha256(idempotency_key.encode('utf-8')).hexdigest()[:12]}"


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

    def get_task(self, task_id: str) -> TaskRecord | None:
        return self.tasks.get(task_id)

    def find_task_by_idempotency(self, key: str) -> TaskRecord | None:
        tid = self.idempotency_index.get(key)
        return self.tasks.get(tid) if tid else None

    def put_task(self, task: TaskRecord) -> None:
        self.tasks[task.task_id] = task
        self.idempotency_index[task.idempotency_key] = task.task_id
        self.save()

    def all_tasks(self) -> list[TaskRecord]:
        return list(self.tasks.values())

    def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        return self.approvals.get(approval_id)

    def put_approval(self, approval: ApprovalRecord) -> None:
        self.approvals[approval.approval_id] = approval
        self.save()

    def all_approvals(self) -> list[ApprovalRecord]:
        return list(self.approvals.values())

    def get_audit(self, audit_id: str) -> dict[str, Any] | None:
        return self.audits.get(audit_id)

    def put_audit(self, audit_id: str, report: dict[str, Any]) -> None:
        self.audits[audit_id] = report
        self.save()

    def count_audits(self) -> int:
        return len(self.audits)

    def append_event(self, ev: dict[str, Any]) -> None:
        self.system_events.append(ev)
        self.save()


class FirestoreStore(StateStore):
    """Firestore Native operational store matching 05_DATA_AND_CRM/DATABASE_SCHEMA.md."""

    backend_name: str = "firestore"

    def __init__(self, project: str, database: str = "(default)") -> None:
        from google.cloud import firestore

        self.project = project
        self.database = database
        self.client = firestore.Client(project=project, database=database)

    def get_task(self, task_id: str) -> TaskRecord | None:
        snap = self.client.collection("tasks").document(task_id).get()
        if not snap.exists:
            return None
        data = snap.to_dict()
        data.pop("id", None)
        return TaskRecord(**data)

    def find_task_by_idempotency(self, key: str) -> TaskRecord | None:
        # O(1) lookup because task_id is deterministic sha256(idempotency_key)
        task = self.get_task(task_id_for_key(key))
        if task and task.idempotency_key == key:
            return task
        return None

    def put_task(self, task: TaskRecord) -> None:
        data = task.model_dump()
        data["id"] = task.task_id
        self.client.collection("tasks").document(task.task_id).set(data)

    def all_tasks(self) -> list[TaskRecord]:
        out: list[TaskRecord] = []
        for snap in self.client.collection("tasks").limit(200).stream():
            d = snap.to_dict()
            d.pop("id", None)
            out.append(TaskRecord(**d))
        return out

    def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        snap = self.client.collection("approvals").document(approval_id).get()
        if not snap.exists:
            return None
        data = snap.to_dict()
        data.pop("id", None)
        return ApprovalRecord(**data)

    def put_approval(self, approval: ApprovalRecord) -> None:
        data = approval.model_dump()
        data["id"] = approval.approval_id
        self.client.collection("approvals").document(approval.approval_id).set(data)

    def all_approvals(self) -> list[ApprovalRecord]:
        out: list[ApprovalRecord] = []
        for snap in self.client.collection("approvals").limit(200).stream():
            d = snap.to_dict()
            d.pop("id", None)
            out.append(ApprovalRecord(**d))
        return out

    def get_audit(self, audit_id: str) -> dict[str, Any] | None:
        snap = self.client.collection("audit_reports").document(audit_id).get()
        return snap.to_dict() if snap.exists else None

    def put_audit(self, audit_id: str, report: dict[str, Any]) -> None:
        data = dict(report)
        data["id"] = audit_id
        self.client.collection("audit_reports").document(audit_id).set(data)

    def count_audits(self) -> int:
        return sum(1 for _ in self.client.collection("audit_reports").select([]).limit(500).stream())

    def append_event(self, ev: dict[str, Any]) -> None:
        self.client.collection("system_events").add(ev)
