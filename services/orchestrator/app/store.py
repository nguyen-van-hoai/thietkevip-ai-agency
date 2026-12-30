"""Pluggable state store: Memory/JSON file (local tests) and Firestore Native (GCP)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .crm_models import CompanyRecord, ContactRecord, LeadRecord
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
        self.companies: dict[str, CompanyRecord] = {}
        self.contacts: dict[str, ContactRecord] = {}
        self.leads: dict[str, LeadRecord] = {}
        self.proposals: dict[str, dict[str, Any]] = {}
        self.customers: dict[str, dict[str, Any]] = {}
        self.projects: dict[str, dict[str, Any]] = {}
        self.maintenance_checks: dict[str, dict[str, Any]] = {}
        self.demo_packs: dict[str, dict[str, Any]] = {}
        self.change_requests: dict[str, dict[str, Any]] = {}
        self.security_config: dict[str, dict[str, Any]] = {}
        self.handover_secrets: dict[str, dict[str, Any]] = {}
        self.blueprints: dict[str, dict[str, Any]] = {}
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
        self.companies = {k: CompanyRecord(**v) for k, v in raw.get("companies", {}).items()}
        self.contacts = {k: ContactRecord(**v) for k, v in raw.get("contacts", {}).items()}
        self.leads = {k: LeadRecord(**v) for k, v in raw.get("leads", {}).items()}
        self.proposals = dict(raw.get("proposals", {}))
        self.customers = dict(raw.get("customers", {}))
        self.projects = dict(raw.get("projects", {}))
        self.maintenance_checks = dict(raw.get("maintenance_checks", {}))
        self.demo_packs = dict(raw.get("demo_packs", {}))
        self.change_requests = dict(raw.get("change_requests", {}))
        self.security_config = dict(raw.get("security_config", {}))
        self.handover_secrets = dict(raw.get("handover_secrets", {}))
        self.blueprints = dict(raw.get("blueprints", {}))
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
            "companies": {k: v.model_dump() for k, v in self.companies.items()},
            "contacts": {k: v.model_dump() for k, v in self.contacts.items()},
            "leads": {k: v.model_dump() for k, v in self.leads.items()},
            "proposals": self.proposals,
            "customers": self.customers,
            "projects": self.projects,
            "maintenance_checks": self.maintenance_checks,
            "demo_packs": self.demo_packs,
            "change_requests": self.change_requests,
            "security_config": self.security_config,
            "handover_secrets": self.handover_secrets,
            "blueprints": self.blueprints,
            "system_events": self.system_events[-1000:],
        }
        tmp = self._json_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._json_path)

    # Tasks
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

    # Approvals
    def get_approval(self, approval_id: str) -> ApprovalRecord | None:
        return self.approvals.get(approval_id)

    def put_approval(self, approval: ApprovalRecord) -> None:
        self.approvals[approval.approval_id] = approval
        self.save()

    def all_approvals(self) -> list[ApprovalRecord]:
        return list(self.approvals.values())

    # Audits
    def get_audit(self, audit_id: str) -> dict[str, Any] | None:
        return self.audits.get(audit_id)

    def put_audit(self, audit_id: str, report: dict[str, Any]) -> None:
        self.audits[audit_id] = report
        self.save()

    def count_audits(self) -> int:
        return len(self.audits)

    def all_audits(self) -> list[dict[str, Any]]:
        return list(self.audits.values())

    def all_agents(self) -> list[dict[str, Any]]:
        return []

    def recent_events(self, limit: int = 30) -> list[dict[str, Any]]:
        return list(reversed(self.system_events[-limit:]))

    # CRM: Companies, Contacts, Leads
    def get_company(self, company_id: str) -> CompanyRecord | None:
        return self.companies.get(company_id)

    def put_company(self, company: CompanyRecord) -> None:
        self.companies[company.id] = company
        self.save()

    def put_contact(self, contact: ContactRecord) -> None:
        self.contacts[contact.id] = contact
        self.save()

    def list_contacts_for_company(self, company_id: str) -> list[ContactRecord]:
        return [c for c in self.contacts.values() if c.company_id == company_id]

    def get_lead(self, lead_id: str) -> LeadRecord | None:
        return self.leads.get(lead_id)

    def put_lead(self, lead: LeadRecord) -> None:
        self.leads[lead.id] = lead
        self.save()

    def all_leads(self) -> list[LeadRecord]:
        return list(self.leads.values())

    # Proposals
    def get_proposal(self, proposal_id: str) -> Any | None:
        from .proposal_service import ProposalRecord

        raw = self.proposals.get(proposal_id)
        return ProposalRecord(**raw) if raw else None

    def put_proposal(self, proposal: Any) -> None:
        self.proposals[proposal.id] = proposal.model_dump()
        self.save()

    def all_proposals(self) -> list[Any]:
        from .proposal_service import ProposalRecord

        return [ProposalRecord(**v) for v in self.proposals.values()]

    # Customers, Projects, Maintenance (Phase 4-5)
    def put_customer(self, customer: Any) -> None:
        self.customers[customer.id] = customer.model_dump()
        self.save()

    def all_customers(self) -> list[Any]:
        from .delivery_service import CustomerRecord

        return [CustomerRecord(**v) for v in self.customers.values()]

    def get_project(self, project_id: str) -> Any | None:
        from .delivery_service import ProjectRecord

        raw = self.projects.get(project_id)
        return ProjectRecord(**raw) if raw else None

    def put_project(self, project: Any) -> None:
        self.projects[project.id] = project.model_dump()
        self.save()

    def all_projects(self) -> list[Any]:
        from .delivery_service import ProjectRecord

        return [ProjectRecord(**v) for v in self.projects.values()]

    def put_maintenance_check(self, rec: Any) -> None:
        self.maintenance_checks[rec.id] = rec.model_dump()
        self.save()

    def all_maintenance_checks(self) -> list[Any]:
        from .maintenance_service import MaintenanceCheckRecord

        return [MaintenanceCheckRecord(**v) for v in self.maintenance_checks.values()]

    # Stage 1: Redesign demo packs (demo + comparison report)
    def get_demo_pack(self, pack_id: str) -> dict[str, Any] | None:
        return self.demo_packs.get(pack_id)

    def put_demo_pack(self, pack_id: str, pack: dict[str, Any]) -> None:
        self.demo_packs[pack_id] = pack
        self.save()

    def all_demo_packs(self) -> list[dict[str, Any]]:
        return list(self.demo_packs.values())

    def all_demo_packs_summary(self) -> list[dict[str, Any]]:
        """Lightweight demo-pack listing excluding heavy `html_content` payloads."""
        out: list[dict[str, Any]] = []
        for d in self.demo_packs.values():
            slim = {k: v for k, v in d.items() if k != "html_content"}
            out.append(slim)
        return out

    # Website Blueprints (structured design/content bridge between Stage 1 Demo and Stage 2 Build)
    def get_blueprint(self, blueprint_id: str) -> dict[str, Any] | None:
        raw = self.blueprints.get(blueprint_id)
        return dict(raw) if raw is not None else None

    def put_blueprint(self, blueprint_id: str, data: dict[str, Any]) -> None:
        self.blueprints[blueprint_id] = dict(data)
        self.save()

    def all_blueprints(self) -> list[dict[str, Any]]:
        return [dict(v) for v in self.blueprints.values()]

    # Stage 4: Change Requests (WF12 closed loop)
    def get_change_request(self, cr_id: str) -> Any | None:
        from .change_request_service import ChangeRequestRecord

        raw = self.change_requests.get(cr_id)
        return ChangeRequestRecord(**raw) if raw else None

    def put_change_request(self, cr: Any) -> None:
        self.change_requests[cr.id] = cr.model_dump()
        self.save()

    def all_change_requests(self) -> list[Any]:
        from .change_request_service import ChangeRequestRecord

        return [ChangeRequestRecord(**v) for v in self.change_requests.values()]

    # Security configuration (Founder auth hash & session epoch)
    def get_security_config(self, doc_id: str) -> dict[str, Any] | None:
        return self.security_config.get(doc_id)

    def put_security_config(self, doc_id: str, data: dict[str, Any]) -> None:
        self.security_config[doc_id] = dict(data)
        self.save()

    # Ephemeral One-Time Handover Secrets (ciphertext wiped on first reveal)
    def get_handover_secret(self, secret_id: str) -> dict[str, Any] | None:
        raw = self.handover_secrets.get(secret_id)
        return dict(raw) if raw is not None else None

    def put_handover_secret(self, secret_id: str, data: dict[str, Any]) -> None:
        self.handover_secrets[secret_id] = dict(data)
        self.save()

    def list_handover_secrets_for_project(self, project_id: str) -> list[dict[str, Any]]:
        return [dict(v) for v in self.handover_secrets.values() if v.get("project_id") == project_id]

    def all_handover_secrets_summary(self) -> list[dict[str, Any]]:
        """Batch fetch sanitized handover secret metadata across all projects (avoids N+1 queries)."""
        return [{k: v for k, v in d.items() if k != "crypto"} for d in self.handover_secrets.values()]

    def consume_handover_secret(
        self,
        secret_id: str,
        *,
        now_iso: str,
        decrypt_fn: Any,
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        doc = self.handover_secrets.get(secret_id)
        if doc is None:
            return None
        plaintext = decrypt_fn(doc)
        doc["status"] = "consumed"
        doc["consumed_at"] = now_iso
        doc["crypto"] = None
        self.handover_secrets[secret_id] = doc
        self.save()
        return dict(doc), plaintext

    # Events
    def append_event(self, ev: dict[str, Any]) -> None:
        self.system_events.append(ev)
        self.save()

    # Safe deletion helpers (used strictly by Founder-triggered simulation purge)
    def delete_project(self, project_id: str) -> bool:
        existed = self.projects.pop(project_id, None) is not None
        if existed:
            self.save()
        return existed

    def delete_customer(self, customer_id: str) -> bool:
        existed = self.customers.pop(customer_id, None) is not None
        if existed:
            self.save()
        return existed

    def delete_approval(self, approval_id: str) -> bool:
        existed = self.approvals.pop(approval_id, None) is not None
        if existed:
            self.save()
        return existed

    def delete_change_request(self, cr_id: str) -> bool:
        existed = self.change_requests.pop(cr_id, None) is not None
        if existed:
            self.save()
        return existed

    def delete_maintenance_check(self, check_id: str) -> bool:
        existed = self.maintenance_checks.pop(check_id, None) is not None
        if existed:
            self.save()
        return existed

    def delete_handover_secret(self, secret_id: str) -> bool:
        existed = self.handover_secrets.pop(secret_id, None) is not None
        if existed:
            self.save()
        return existed

    def delete_task(self, task_id: str) -> bool:
        t = self.tasks.pop(task_id, None)
        if t is not None:
            self.idempotency_index.pop(t.idempotency_key, None)
            self.save()
            return True
        return False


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

    def all_audits(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for snap in self.client.collection("audit_reports").limit(100).stream():
            d = snap.to_dict() or {}
            d.setdefault("audit_id", snap.id)
            out.append(d)
        return out

    def all_agents(self) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self.client.collection("agents").limit(20).stream() if s.to_dict()]

    def recent_events(self, limit: int = 30) -> list[dict[str, Any]]:
        from google.cloud import firestore

        snaps = (
            self.client.collection("system_events")
            .order_by("timestamp", direction=firestore.Query.DESCENDING)
            .limit(limit)
            .stream()
        )
        return [s.to_dict() for s in snaps if s.to_dict()]

    def get_company(self, company_id: str) -> CompanyRecord | None:
        snap = self.client.collection("companies").document(company_id).get()
        return CompanyRecord(**snap.to_dict()) if snap.exists else None

    def put_company(self, company: CompanyRecord) -> None:
        self.client.collection("companies").document(company.id).set(company.model_dump())

    def put_contact(self, contact: ContactRecord) -> None:
        self.client.collection("contacts").document(contact.id).set(contact.model_dump())

    def list_contacts_for_company(self, company_id: str) -> list[ContactRecord]:
        from google.cloud.firestore_v1.base_query import FieldFilter

        snaps = (
            self.client.collection("contacts")
            .where(filter=FieldFilter("company_id", "==", company_id))
            .limit(50)
            .stream()
        )
        return [ContactRecord(**s.to_dict()) for s in snaps]

    def get_lead(self, lead_id: str) -> LeadRecord | None:
        snap = self.client.collection("leads").document(lead_id).get()
        return LeadRecord(**snap.to_dict()) if snap.exists else None

    def put_lead(self, lead: LeadRecord) -> None:
        self.client.collection("leads").document(lead.id).set(lead.model_dump())

    def all_leads(self) -> list[LeadRecord]:
        return [LeadRecord(**s.to_dict()) for s in self.client.collection("leads").limit(500).stream()]

    def get_proposal(self, proposal_id: str) -> Any | None:
        from .proposal_service import ProposalRecord

        snap = self.client.collection("proposals").document(proposal_id).get()
        return ProposalRecord(**snap.to_dict()) if snap.exists else None

    def put_proposal(self, proposal: Any) -> None:
        self.client.collection("proposals").document(proposal.id).set(proposal.model_dump())

    def all_proposals(self) -> list[Any]:
        from .proposal_service import ProposalRecord

        return [ProposalRecord(**s.to_dict()) for s in self.client.collection("proposals").limit(200).stream()]

    def put_customer(self, customer: Any) -> None:
        self.client.collection("customers").document(customer.id).set(customer.model_dump())

    def all_customers(self) -> list[Any]:
        from .delivery_service import CustomerRecord

        return [CustomerRecord(**s.to_dict()) for s in self.client.collection("customers").limit(200).stream()]

    def get_project(self, project_id: str) -> Any | None:
        from .delivery_service import ProjectRecord

        snap = self.client.collection("projects").document(project_id).get()
        return ProjectRecord(**snap.to_dict()) if snap.exists else None

    def put_project(self, project: Any) -> None:
        self.client.collection("projects").document(project.id).set(project.model_dump())

    def all_projects(self) -> list[Any]:
        from .delivery_service import ProjectRecord

        return [ProjectRecord(**s.to_dict()) for s in self.client.collection("projects").limit(200).stream()]

    def put_maintenance_check(self, rec: Any) -> None:
        self.client.collection("maintenance_checks").document(rec.id).set(rec.model_dump())

    def all_maintenance_checks(self) -> list[Any]:
        from .maintenance_service import MaintenanceCheckRecord

        return [MaintenanceCheckRecord(**s.to_dict()) for s in self.client.collection("maintenance_checks").limit(200).stream()]

    def get_demo_pack(self, pack_id: str) -> dict[str, Any] | None:
        snap = self.client.collection("demo_packs").document(pack_id).get()
        return snap.to_dict() if snap.exists else None

    def put_demo_pack(self, pack_id: str, pack: dict[str, Any]) -> None:
        self.client.collection("demo_packs").document(pack_id).set(pack)

    def all_demo_packs(self) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self.client.collection("demo_packs").limit(200).stream() if s.to_dict()]

    def all_demo_packs_summary(self) -> list[dict[str, Any]]:
        """Project only lightweight metadata fields in Firestore so heavy `html_content` is never transferred."""
        fields = [
            "id", "version", "parent_pack_id", "design_mode", "model_used", "content_source",
            "has_reference_image", "is_google_sites_template", "reference_url",
            "source_images_count", "layout_style", "color_override", "revision_feedback",
            "revision_note", "domain", "niche", "demo_url", "preview_path", "report_doc_url",
            "email_draft_id", "email_markdown", "approval_id", "status", "expires_at",
            "created_at", "blueprint_id", "content.brand_name", "profile.site_name", "comparison",
        ]
        snaps = self.client.collection("demo_packs").select(fields).limit(200).stream()
        return [s.to_dict() for s in snaps if s.to_dict()]

    def get_blueprint(self, blueprint_id: str) -> dict[str, Any] | None:
        snap = self.client.collection("website_blueprints").document(blueprint_id).get()
        return snap.to_dict() if snap.exists else None

    def put_blueprint(self, blueprint_id: str, data: dict[str, Any]) -> None:
        self.client.collection("website_blueprints").document(blueprint_id).set(dict(data))

    def all_blueprints(self) -> list[dict[str, Any]]:
        return [s.to_dict() for s in self.client.collection("website_blueprints").limit(200).stream() if s.to_dict()]

    def get_change_request(self, cr_id: str) -> Any | None:
        from .change_request_service import ChangeRequestRecord

        snap = self.client.collection("change_requests").document(cr_id).get()
        return ChangeRequestRecord(**snap.to_dict()) if snap.exists else None

    def put_change_request(self, cr: Any) -> None:
        self.client.collection("change_requests").document(cr.id).set(cr.model_dump())

    def all_change_requests(self) -> list[Any]:
        from .change_request_service import ChangeRequestRecord

        return [ChangeRequestRecord(**s.to_dict()) for s in self.client.collection("change_requests").limit(200).stream()]

    def get_security_config(self, doc_id: str) -> dict[str, Any] | None:
        snap = self.client.collection("security_config").document(doc_id).get()
        return snap.to_dict() if snap.exists else None

    def put_security_config(self, doc_id: str, data: dict[str, Any]) -> None:
        self.client.collection("security_config").document(doc_id).set(dict(data))

    def get_handover_secret(self, secret_id: str) -> dict[str, Any] | None:
        snap = self.client.collection("handover_secrets").document(secret_id).get()
        return snap.to_dict() if snap.exists else None

    def put_handover_secret(self, secret_id: str, data: dict[str, Any]) -> None:
        self.client.collection("handover_secrets").document(secret_id).set(dict(data))

    def list_handover_secrets_for_project(self, project_id: str) -> list[dict[str, Any]]:
        from google.cloud.firestore_v1.base_query import FieldFilter

        snaps = (
            self.client.collection("handover_secrets")
            .where(filter=FieldFilter("project_id", "==", project_id))
            .limit(30)
            .stream()
        )
        return [s.to_dict() for s in snaps if s.to_dict()]

    def all_handover_secrets_summary(self) -> list[dict[str, Any]]:
        """Single batch Firestore projection (zero crypto bytes transferred, eliminates N+1)."""
        fields = [
            "id", "project_id", "domain", "customer_name", "implementation_type",
            "status", "ttl_hours", "created_at", "expires_at", "consumed_at",
            "revoked_at", "has_admin_password", "has_hosting_credentials",
            "has_domain_credentials", "is_simulation",
        ]
        snaps = self.client.collection("handover_secrets").select(fields).limit(300).stream()
        return [s.to_dict() for s in snaps if s.to_dict()]

    def consume_handover_secret(
        self,
        secret_id: str,
        *,
        now_iso: str,
        decrypt_fn: Any,
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        from google.cloud import firestore

        doc_ref = self.client.collection("handover_secrets").document(secret_id)
        transaction = self.client.transaction()

        @firestore.transactional
        def _txn(txn: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
            snap = doc_ref.get(transaction=txn)
            if not snap.exists:
                return None
            doc = snap.to_dict() or {}
            plaintext = decrypt_fn(doc)
            updated = dict(doc)
            updated["status"] = "consumed"
            updated["consumed_at"] = now_iso
            updated["crypto"] = None
            txn.set(doc_ref, updated)
            return updated, plaintext

        return _txn(transaction)

    def append_event(self, ev: dict[str, Any]) -> None:
        self.client.collection("system_events").add(ev)

    def delete_project(self, project_id: str) -> bool:
        ref = self.client.collection("projects").document(project_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False

    def delete_customer(self, customer_id: str) -> bool:
        ref = self.client.collection("customers").document(customer_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False

    def delete_approval(self, approval_id: str) -> bool:
        ref = self.client.collection("approvals").document(approval_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False

    def delete_change_request(self, cr_id: str) -> bool:
        ref = self.client.collection("change_requests").document(cr_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False

    def delete_maintenance_check(self, check_id: str) -> bool:
        ref = self.client.collection("maintenance_checks").document(check_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False

    def delete_handover_secret(self, secret_id: str) -> bool:
        ref = self.client.collection("handover_secrets").document(secret_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False

    def delete_task(self, task_id: str) -> bool:
        ref = self.client.collection("tasks").document(task_id)
        if ref.get().exists:
            ref.delete()
            return True
        return False
