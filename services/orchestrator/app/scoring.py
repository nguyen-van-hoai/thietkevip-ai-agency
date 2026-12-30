"""WF02 – Deterministic Lead Qualification & Scoring Engine (05_DATA_AND_CRM/LEAD_SCORING.md).

Scores are strictly internal prioritization signals (0-100), never verified budget or buying intent.
"""
from __future__ import annotations

from .crm_models import (
    ADJACENT_B2B_NICHES,
    APPROVED_PRIORITY_NICHES,
    ContactChannel,
    ContactRecord,
    LeadClass,
    LeadNiche,
    LeadSignals,
    ScoreBreakdown,
)


def classify_score(total: int) -> LeadClass:
    if total >= 80:
        return LeadClass.A
    if total >= 60:
        return LeadClass.B
    if total >= 40:
        return LeadClass.C
    return LeadClass.D


def compute_lead_score(
    niche: LeadNiche,
    signals: LeadSignals,
    contacts: list[ContactRecord],
    tax_code: str | None = None,
) -> tuple[ScoreBreakdown, LeadClass]:
    # 1. Business fit (0–25)
    if niche.value in APPROVED_PRIORITY_NICHES:
        niche_pts = 15
    elif niche.value in ADJACENT_B2B_NICHES:
        niche_pts = 8
    else:
        niche_pts = 0
    entity_pts = 5 if (signals.has_verifiable_legal_entity or bool(tax_code)) else 0
    scale_pts = 5 if signals.sme_scale_indicator else 0
    business_fit = min(25, niche_pts + entity_pts + scale_pts)

    # 2. Website improvement opportunity (0–30) — strictly from measured A03 audit score when available
    website_opportunity = min(30, max(0, signals.audit_opportunity_score or 0))

    # 3. Commercial potential (0–20)
    commercial_potential = (10 if signals.has_b2b_catalog else 0) + (
        10 if signals.has_multi_location_or_factory else 0
    )

    # 4. Contact availability (0–15) — public corporate channels only (Decree 13 compliant)
    active_corp = [c for c in contacts if c.status == "active" and not c.is_personal]
    has_email = any(c.channel == ContactChannel.BUSINESS_EMAIL for c in active_corp)
    has_phone_or_zalo = any(
        c.channel in (ContactChannel.BUSINESS_PHONE, ContactChannel.ZALO_OA) for c in active_corp
    )
    contact_availability = (8 if has_email else 0) + (7 if has_phone_or_zalo else 0)

    # 5. Project readiness (0–10)
    project_readiness = (5 if signals.stale_site_or_copyright else 0) + (
        5 if signals.active_marketing_or_hiring else 0
    )

    total = business_fit + website_opportunity + commercial_potential + contact_availability + project_readiness

    # Separate measured website technical quality (0-100, higher = healthier site; None if not yet audited)
    website_quality_score: int | None = None
    if signals.audit_opportunity_score is not None:
        # audit_opportunity_score (0..30) measures technical defects; invert cleanly to 0..100 health index
        website_quality_score = max(0, min(100, round(100 - (signals.audit_opportunity_score / 30.0) * 100)))

    reasons: list[str] = []
    if niche.value in APPROVED_PRIORITY_NICHES:
        reasons.append(f"Thuộc ngành ưu tiên cao ({niche.value}, +{niche_pts}đ)")
    elif niche.value in ADJACENT_B2B_NICHES:
        reasons.append(f"Ngành B2B mở rộng ({niche.value}, +{niche_pts}đ)")
    if signals.audit_opportunity_score is not None and signals.audit_opportunity_score > 0:
        reasons.append(f"Website hiện tại còn nhiều điểm cần cải thiện (Chất lượng đo: {website_quality_score}/100 · Cơ hội +{website_opportunity}đ)")
    elif signals.audit_opportunity_score is None:
        reasons.append("Chưa quét kỹ thuật website — chạy Phân tích để xác định điểm chất lượng thật")
    if commercial_potential > 0:
        reasons.append(f"Có tiềm năng B2B rõ nét (danh mục/nhà xưởng, +{commercial_potential}đ)")
    if contact_availability > 0:
        reasons.append(f"Có kênh liên hệ doanh nghiệp công khai (+{contact_availability}đ)")
    else:
        reasons.append("Chưa tìm thấy email/hotline doanh nghiệp công khai")
    if signals.stale_site_or_copyright:
        reasons.append("Giao diện/bản quyền website đã cũ (+5đ)")

    breakdown = ScoreBreakdown(
        business_fit=business_fit,
        website_opportunity=website_opportunity,
        commercial_potential=commercial_potential,
        contact_availability=contact_availability,
        project_readiness=project_readiness,
        total=total,
        website_quality_score=website_quality_score,
        opportunity_reasons=reasons,
    )
    return breakdown, classify_score(total)
