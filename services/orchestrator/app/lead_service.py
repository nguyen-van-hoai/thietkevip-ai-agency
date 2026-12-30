"""A02 Lead Generation & WF02 Qualification Service."""
from __future__ import annotations

import hashlib
from typing import Any, Callable

from .audit_bridge import run_node_audit, validate_public_url
from .crm_models import (
    CompanyRecord,
    ContactChannel,
    ContactInput,
    ContactRecord,
    DiscoverWebsiteLeadRequest,
    LeadClass,
    LeadDismissRequest,
    LeadIngestRequest,
    LeadNiche,
    LeadRecord,
    LeadStatus,
    LeadUpdateRequest,
    QualifyLeadRequest,
    classify_contact_personal,
    company_id_for_domain,
    lead_id_for_company,
    normalize_domain,
)
from .engine import NotFoundError
from .models import utc_now_iso
from .scoring import compute_lead_score
from .store import StateStore


class SalesEngineService:
    def __init__(
        self,
        store: StateStore,
        audit_runner: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.store = store
        self.audit_runner = audit_runner or run_node_audit

    def _store_contact_if_compliant(
        self,
        company_id: str,
        domain: str,
        ci: ContactInput,
        created_by: str,
    ) -> tuple[ContactRecord | None, str | None]:
        is_personal = classify_contact_personal(ci.channel, ci.value, domain)
        if is_personal and not ci.explicit_public_business_channel:
            return None, f"Skipped personal contact ({ci.channel.value}) per Decree 13/2023"
        val_clean = ci.value.strip()
        cid = hashlib.sha256(f"{company_id}|{ci.channel.value}|{val_clean.lower()}".encode("utf-8")).hexdigest()[:16]
        rec = ContactRecord(
            id=f"cnt_{cid}",
            company_id=company_id,
            channel=ci.channel,
            value=val_clean,
            is_personal=False if ci.explicit_public_business_channel else is_personal,
            legal_basis="public_business_contact_page" if ci.explicit_public_business_channel else "public_corporate_disclosure",
            source_url=ci.source_url,
            created_by=created_by,
        )
        self.store.put_contact(rec)
        return rec, None

    def ingest_lead(self, req: LeadIngestRequest) -> dict[str, Any]:
        domain = normalize_domain(req.website)
        comp_id = company_id_for_domain(domain)
        lead_id = lead_id_for_company(comp_id)
        now = utc_now_iso()

        existing_comp = self.store.get_company(comp_id)
        deduplicated = existing_comp is not None

        if existing_comp is not None:
            if req.source_url not in existing_comp.source_urls:
                existing_comp.source_urls.append(req.source_url)
            if req.tax_code and not existing_comp.tax_code:
                existing_comp.tax_code = req.tax_code
            if req.size_hint and not existing_comp.size_hint:
                existing_comp.size_hint = req.size_hint
            existing_comp.updated_at = now
            existing_comp.version += 1
            self.store.put_company(existing_comp)
            company = existing_comp
        else:
            company = CompanyRecord(
                id=comp_id,
                legal_name=req.legal_name,
                domain=domain,
                industry=req.niche.value,
                province=req.province,
                tax_code=req.tax_code,
                size_hint=req.size_hint,
                source_urls=[req.source_url],
                collected_at=req.collected_at,
                created_by=req.created_by,
            )
            self.store.put_company(company)

        accepted_contacts: list[ContactRecord] = []
        skipped_contacts: list[str] = []
        for ci in req.contacts:
            rec, skip_reason = self._store_contact_if_compliant(comp_id, domain, ci, req.created_by)
            if rec is not None:
                accepted_contacts.append(rec)
            elif skip_reason:
                skipped_contacts.append(skip_reason)

        all_contacts = self.store.list_contacts_for_company(comp_id)
        primary_contact = self._pick_primary_contact(all_contacts)

        existing_lead = self.store.get_lead(lead_id)
        if existing_lead is not None:
            if primary_contact and not existing_lead.primary_contact:
                existing_lead.primary_contact = primary_contact
            existing_lead.updated_at = now
            existing_lead.version += 1
            self.store.put_lead(existing_lead)
            lead = existing_lead
        else:
            lead = LeadRecord(
                id=lead_id,
                company_id=comp_id,
                company_name=company.legal_name,
                domain=domain,
                niche=req.niche,
                province=req.province,
                primary_contact=primary_contact,
                source_url=req.source_url,
                collected_at=req.collected_at,
                signals=req.signals,
                created_by=req.created_by,
            )
            self.store.put_lead(lead)
            self.store.append_event({
                "timestamp": now,
                "type": "lead.created",
                "severity": "info",
                "actor": req.created_by,
                "target_ref": lead_id,
                "details": f"domain={domain}, niche={req.niche.value}, source={req.source_url}",
            })

        return {
            "deduplicated": deduplicated,
            "company": company.model_dump(),
            "lead": lead.model_dump(),
            "contacts_saved": len(accepted_contacts),
            "contacts_skipped": skipped_contacts,
        }

    @staticmethod
    def _pick_primary_contact(contacts: list[ContactRecord]) -> str:
        active = [c for c in contacts if c.status == "active" and not c.is_personal]
        if not active:
            return ""
        emails = [c.value for c in active if c.channel == ContactChannel.BUSINESS_EMAIL]
        phones = [c.value for c in active if c.channel == ContactChannel.BUSINESS_PHONE]
        zalo = [c.value for c in active if c.channel == ContactChannel.ZALO_OA]
        parts = []
        if emails:
            parts.append(emails[0])
        if phones:
            parts.append(phones[0])
        elif zalo:
            parts.append(zalo[0])
        return " | ".join(parts)

    def qualify_lead(self, lead_id: str, req: QualifyLeadRequest) -> dict[str, Any]:
        lead = self.store.get_lead(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead {lead_id} not found")
        company = self.store.get_company(lead.company_id)
        audit_report: dict[str, Any] | None = None

        if req.run_audit:
            target_url = validate_public_url(f"https://{lead.domain}/")
            audit_report = self.audit_runner(url=target_url, strategy=req.strategy)
            audit_id = audit_report["audit_id"]
            self.store.put_audit(audit_id, audit_report)
            lead.latest_audit_id = audit_id
            lead.signals.audit_opportunity_score = int(audit_report.get("opportunity_score", 0))

            # Harvest newly discovered public business contacts & stale-copyright signal from real HTML
            ext = audit_report.get("extracted", {})
            final_url = audit_report.get("final_url", target_url)
            for mail in ext.get("mailtoLinks", [])[:2]:
                self._store_contact_if_compliant(
                    lead.company_id,
                    lead.domain,
                    ContactInput(channel=ContactChannel.BUSINESS_EMAIL, value=mail, source_url=final_url),
                    "A03",
                )
            for tel in ext.get("telLinks", [])[:2]:
                if len(tel.strip()) >= 7:
                    self._store_contact_if_compliant(
                        lead.company_id,
                        lead.domain,
                        ContactInput(channel=ContactChannel.BUSINESS_PHONE, value=tel, source_url=final_url),
                        "A03",
                    )
            if any(f.get("id") == "TECH-STALE-COPYRIGHT" for f in audit_report.get("findings", [])):
                lead.signals.stale_site_or_copyright = True

        contacts = self.store.list_contacts_for_company(lead.company_id)
        lead.primary_contact = self._pick_primary_contact(contacts)
        breakdown, lead_class = compute_lead_score(
            niche=lead.niche,
            signals=lead.signals,
            contacts=contacts,
            tax_code=company.tax_code if company else None,
        )
        lead.score = breakdown.total
        lead.website_quality_score = breakdown.website_quality_score
        lead.score_breakdown = breakdown
        lead.lead_class = lead_class
        if lead.status == LeadStatus.NEW:
            lead.status = LeadStatus.DISQUALIFIED if lead_class == LeadClass.D else LeadStatus.QUALIFIED

        if lead_class == LeadClass.A:
            lead.next_action = "Ưu tiên A: Rà soát audit & tạo bản Demo đề xuất"
        elif lead_class == LeadClass.B:
            lead.next_action = "Ưu tiên B: Audit chi tiết & chuẩn bị bản Demo"
        elif lead_class == LeadClass.C:
            lead.next_action = "Ưu tiên C: Theo dõi & chăm sóc định kỳ"
        else:
            lead.next_action = "Không ưu tiên (<40 điểm)"

        lead.updated_at = utc_now_iso()
        lead.version += 1
        self.store.put_lead(lead)
        self.store.append_event({
            "timestamp": lead.updated_at,
            "type": "lead.qualified",
            "severity": "info",
            "actor": "A02",
            "target_ref": lead.id,
            "details": f"score={lead.score}, class={lead_class.value}, audit={lead.latest_audit_id}",
        })
        return {
            "lead": lead.model_dump(),
            "audit_summary": (
                {
                    "audit_id": audit_report["audit_id"],
                    "final_url": audit_report["final_url"],
                    "http_status": audit_report["http_status"],
                    "opportunity_score": audit_report["opportunity_score"],
                    "findings_count": len(audit_report.get("findings", [])),
                    "psi": audit_report.get("psi"),
                    "files": audit_report.get("_files"),
                }
                if audit_report
                else None
            ),
        }

    def discover_and_qualify(self, req: DiscoverWebsiteLeadRequest) -> dict[str, Any]:
        ingest = self.ingest_lead(
            LeadIngestRequest(
                legal_name=req.legal_name,
                website=req.website,
                niche=req.niche,
                province=req.province,
                tax_code=req.tax_code,
                size_hint=req.size_hint,
                source_url=req.source_url,
                signals=req.signals,
            )
        )
        lead_id = ingest["lead"]["id"]
        qualified = self.qualify_lead(
            lead_id,
            QualifyLeadRequest(run_audit=req.run_audit, strategy=req.strategy),
        )
        return {
            "deduplicated": ingest["deduplicated"],
            "company": ingest["company"],
            "lead": qualified["lead"],
            "audit_summary": qualified["audit_summary"],
        }

    def update_lead(self, lead_id: str, req: LeadUpdateRequest) -> LeadRecord:
        lead = self.store.get_lead(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead {lead_id} not found")
        now = utc_now_iso()
        changed: list[str] = []

        if req.status is not None and req.status != lead.status:
            changed.append(f"status:{lead.status.value}->{req.status.value}")
            lead.status = req.status
        if req.niche is not None and req.niche != lead.niche:
            changed.append(f"niche:{req.niche.value}")
            lead.niche = req.niche
        if req.province is not None:
            p = req.province.strip()
            if p and p != lead.province:
                changed.append(f"province:{p}")
                lead.province = p
        if req.primary_contact is not None:
            pc = req.primary_contact.strip()
            if pc != lead.primary_contact:
                changed.append("primary_contact")
                lead.primary_contact = pc
        if req.contact_person is not None:
            cp = req.contact_person.strip()
            if cp != lead.contact_person:
                changed.append("contact_person")
                lead.contact_person = cp
        if req.next_action is not None:
            na = req.next_action.strip()
            if na != lead.next_action:
                changed.append("next_action")
                lead.next_action = na
        if req.follow_up_date is not None and req.follow_up_date != lead.follow_up_date:
            changed.append(f"follow_up:{req.follow_up_date or 'cleared'}")
            lead.follow_up_date = req.follow_up_date
        if req.estimated_value_vnd is not None and req.estimated_value_vnd != lead.estimated_value_vnd:
            changed.append(f"est_vnd:{req.estimated_value_vnd}")
            lead.estimated_value_vnd = req.estimated_value_vnd
        if req.notes is not None and req.notes.strip() != lead.notes:
            changed.append("notes")
            lead.notes = req.notes.strip()

        if req.log_note and req.log_note.strip():
            entry = {
                "timestamp": now,
                "actor": req.actor,
                "channel": req.log_channel,
                "note": req.log_note.strip(),
            }
            lead.activity_log = ([entry] + list(lead.activity_log or []))[:50]
            changed.append(f"log:{req.log_channel}")

        lead.updated_at = now
        lead.version += 1
        self.store.put_lead(lead)
        self.store.append_event({
            "timestamp": now,
            "type": "lead.updated",
            "severity": "info",
            "actor": req.actor,
            "target_ref": lead.id,
            "details": f"{lead.domain}: {', '.join(changed) or 'no_change'}",
        })
        return lead

    def dismiss_lead(self, lead_id: str, req: LeadDismissRequest) -> LeadRecord:
        """Dismiss an opportunity cleanly with recorded reason and optional revisit date."""
        lead = self.store.get_lead(lead_id)
        if lead is None:
            raise NotFoundError(f"Lead {lead_id} not found")
        now = utc_now_iso()
        lead.status = LeadStatus.DISQUALIFIED
        lead.dismiss_reason = req.reason.strip()
        if req.revisit_date.strip():
            lead.follow_up_date = req.revisit_date.strip()
            lead.next_action = f"Đã bỏ qua ({lead.dismiss_reason}) — hẹn xem lại {lead.follow_up_date}"
        else:
            lead.next_action = f"Đã bỏ qua: {lead.dismiss_reason}"
        entry = {
            "timestamp": now,
            "actor": req.actor,
            "channel": "note",
            "note": f"[Bỏ qua cơ hội] {lead.dismiss_reason}" + (f" · Xem lại: {lead.follow_up_date}" if lead.follow_up_date else ""),
        }
        lead.activity_log = ([entry] + list(lead.activity_log or []))[:50]
        lead.updated_at = now
        lead.version += 1
        self.store.put_lead(lead)
        self.store.append_event({
            "timestamp": now,
            "type": "lead.dismissed",
            "severity": "info",
            "actor": req.actor,
            "target_ref": lead.id,
            "details": f"{lead.domain}: reason={lead.dismiss_reason}, revisit={lead.follow_up_date or 'none'}",
        })
        return lead

    def list_leads(
        self,
        niche: LeadNiche | None = None,
        lead_class: LeadClass | None = None,
        status: LeadStatus | None = None,
    ) -> list[LeadRecord]:
        items = self.store.all_leads()
        if niche:
            items = [x for x in items if x.niche == niche]
        if lead_class:
            items = [x for x in items if x.lead_class == lead_class]
        if status:
            items = [x for x in items if x.status == status]
        return sorted(items, key=lambda x: (x.score if x.score is not None else -1, x.updated_at), reverse=True)
