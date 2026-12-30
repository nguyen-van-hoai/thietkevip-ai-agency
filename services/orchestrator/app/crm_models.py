"""CRM, Lead Generation (A02), and Qualification (WF02) domain models.

Enforces Master Plan §2.3, §8, §15, WF01/WF02, and Vietnam Decree 13/2023 data minimization.
"""
from __future__ import annotations

import hashlib
import ipaddress
import re
from enum import Enum
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

from .models import utc_now_iso

DOMAIN_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")
PERSONAL_EMAIL_DOMAINS = frozenset({
    "gmail.com",
    "yahoo.com",
    "yahoo.com.vn",
    "hotmail.com",
    "outlook.com",
    "live.com",
    "icloud.com",
    "me.com",
    "ymail.com",
})
ROLE_EMAIL_PREFIXES = frozenset({
    "info",
    "contact",
    "sales",
    "sale",
    "kinhdoanh",
    "cskh",
    "support",
    "lienhe",
    "office",
    "admin",
    "baogia",
    "duan",
    "project",
    "marketing",
    "hello",
    "hi",
    "company",
    "congty",
})

APPROVED_PRIORITY_NICHES = frozenset({"xay_dung", "dien_mat_troi", "san_xuat_b2b"})
ADJACENT_B2B_NICHES = frozenset({"dich_vu_b2b", "noi_that_kien_truc", "co_khi", "logistics_b2b"})


class LeadNiche(str, Enum):
    XAY_DUNG = "xay_dung"
    DIEN_MAT_TROI = "dien_mat_troi"
    SAN_XUAT_B2B = "san_xuat_b2b"
    DICH_VU_B2B = "dich_vu_b2b"
    NOI_THAT_KIEN_TRUC = "noi_that_kien_truc"
    CO_KHI = "co_khi"
    KHAC = "khac"


class LeadClass(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class LeadStatus(str, Enum):
    NEW = "new"
    QUALIFIED = "qualified"
    CONTACTED = "contacted"
    CALL_BOOKED = "call_booked"
    AUDIT_SOLD = "audit_sold"
    PROPOSAL = "proposal"
    WON = "won"
    LOST = "lost"
    DISQUALIFIED = "disqualified"


class ContactChannel(str, Enum):
    BUSINESS_EMAIL = "business_email"
    BUSINESS_PHONE = "business_phone"
    ZALO_OA = "zalo_oa"


def normalize_domain(raw: str) -> str:
    s = raw.strip().lower()
    if not s:
        raise ValueError("Domain cannot be empty")
    if "://" not in s:
        s = f"https://{s}"
    parsed = urlparse(s)
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise ValueError(f"Invalid or local domain: {raw}")
    try:
        ipaddress.ip_address(host)
        raise ValueError(f"IP address is not a valid company domain: {raw}")
    except ValueError as exc:
        if "not a valid company domain" in str(exc):
            raise
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError(f"Invalid IDNA domain: {raw}") from exc
    if not DOMAIN_RE.match(ascii_host):
        raise ValueError(f"Malformed domain: {raw}")
    return ascii_host


def company_id_for_domain(normalized_domain: str) -> str:
    return hashlib.sha256(normalized_domain.encode("utf-8")).hexdigest()[:20]


def lead_id_for_company(company_id: str) -> str:
    return f"lead_{company_id}"


def classify_contact_personal(channel: ContactChannel, value: str, company_domain: str) -> bool:
    """Decree 13/2023 guard: distinguish public corporate channels from personal emails."""
    if channel != ContactChannel.BUSINESS_EMAIL:
        return False
    v = value.strip().lower()
    if "@" not in v:
        return True
    local, dom = v.split("@", 1)
    if dom == company_domain or dom.endswith(f".{company_domain}"):
        return False
    if dom in PERSONAL_EMAIL_DOMAINS:
        # Role-named address like info.company@gmail.com may still be public business if explicitly published,
        # but by default free-webmail is treated as personal unless explicitly declared as official channel.
        return local not in ROLE_EMAIL_PREFIXES
    return False


class ContactInput(BaseModel):
    channel: ContactChannel
    value: str = Field(min_length=4, max_length=200)
    source_url: str = Field(min_length=8, max_length=500)
    explicit_public_business_channel: bool = False

    @field_validator("source_url")
    @classmethod
    def valid_source_url(cls, v: str) -> str:
        p = urlparse(v.strip())
        if p.scheme not in ("http", "https") or not p.netloc:
            raise ValueError("Contact source_url must be a valid http(s) URL")
        return v.strip()


class LeadSignals(BaseModel):
    """Observable public signals for WF02 internal prioritization (never fabricated)."""
    has_verifiable_legal_entity: bool = False
    sme_scale_indicator: bool = False
    has_b2b_catalog: bool = False
    has_multi_location_or_factory: bool = False
    stale_site_or_copyright: bool = False
    active_marketing_or_hiring: bool = False
    audit_opportunity_score: int | None = Field(default=None, ge=0, le=30)


class LeadIngestRequest(BaseModel):
    legal_name: str = Field(min_length=2, max_length=200)
    website: str = Field(min_length=4, max_length=300)
    niche: LeadNiche
    province: str = Field(default="VN", min_length=2, max_length=80)
    tax_code: str | None = Field(default=None, max_length=30)
    size_hint: str | None = Field(default=None, max_length=60)
    source_url: str = Field(min_length=8, max_length=500)
    collected_at: str = Field(default_factory=utc_now_iso)
    contacts: list[ContactInput] = Field(default_factory=list)
    signals: LeadSignals = Field(default_factory=LeadSignals)
    created_by: str = "A02"

    @field_validator("legal_name", "province")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if any(ord(c) < 32 for c in v):
            raise ValueError("Control characters not allowed")
        return v.strip()

    @field_validator("source_url")
    @classmethod
    def valid_source_url(cls, v: str) -> str:
        p = urlparse(v.strip())
        if p.scheme not in ("http", "https") or not p.netloc:
            raise ValueError("source_url must be a valid http(s) URL")
        return v.strip()


class CompanyRecord(BaseModel):
    id: str
    legal_name: str
    domain: str
    industry: str
    province: str
    tax_code: str | None = None
    size_hint: str | None = None
    source_urls: list[str] = Field(default_factory=list)
    collected_at: str
    status: str = "active"
    source: str = "A02"
    created_by: str = "A02"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class ContactRecord(BaseModel):
    id: str
    company_id: str
    channel: ContactChannel
    value: str
    is_personal: bool = False
    legal_basis: str = "public_corporate_disclosure"
    source_url: str
    status: str = "active"
    created_by: str = "A02"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class ScoreBreakdown(BaseModel):
    business_fit: int = Field(ge=0, le=25)
    website_opportunity: int = Field(ge=0, le=30)
    commercial_potential: int = Field(ge=0, le=20)
    contact_availability: int = Field(ge=0, le=15)
    project_readiness: int = Field(ge=0, le=10)
    total: int = Field(ge=0, le=100)
    website_quality_score: int | None = Field(default=None, ge=0, le=100)
    opportunity_reasons: list[str] = Field(default_factory=list)
    scoring_version: str = "wf02-v2"
    signal_note: str = "Internal prioritization signal only — not verified budget or buying intent (MP WF02)."


class LeadDismissRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=300)
    revisit_date: str = Field(default="", max_length=20)
    actor: str = Field(default="founder", min_length=2, max_length=40)


class LeadRecord(BaseModel):
    id: str
    company_id: str
    company_name: str
    domain: str
    niche: LeadNiche
    province: str = "VN"
    primary_contact: str = ""
    score: int | None = None
    website_quality_score: int | None = None
    score_breakdown: ScoreBreakdown | None = None
    lead_class: LeadClass | None = None
    status: LeadStatus = LeadStatus.NEW
    dismiss_reason: str = ""
    latest_audit_id: str | None = None
    latest_audit_url: str = ""
    source_url: str
    collected_at: str
    next_action: str = "Chạy kiểm toán & chấm điểm WF02"
    contact_person: str = ""
    follow_up_date: str = ""
    estimated_value_vnd: int = 0
    notes: str = ""
    activity_log: list[dict[str, Any]] = Field(default_factory=list)
    signals: LeadSignals = Field(default_factory=LeadSignals)
    source: str = "A02"
    created_by: str = "A02"
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class QualifyLeadRequest(BaseModel):
    run_audit: bool = False
    strategy: str = Field(default="mobile", pattern="^(mobile|desktop)$")


class DiscoverWebsiteLeadRequest(BaseModel):
    legal_name: str = Field(min_length=2, max_length=200)
    website: str = Field(min_length=8, max_length=500)
    niche: LeadNiche
    province: str = Field(default="VN", min_length=2, max_length=80)
    source_url: str = Field(min_length=8, max_length=500)
    tax_code: str | None = None
    size_hint: str | None = None
    signals: LeadSignals = Field(default_factory=LeadSignals)
    run_audit: bool = True
    strategy: str = Field(default="mobile", pattern="^(mobile|desktop)$")


class LeadUpdateRequest(BaseModel):
    """Founder CRM update: status, contact info, follow-up date, notes & interaction log."""
    status: LeadStatus | None = None
    niche: LeadNiche | None = None
    province: str | None = Field(default=None, max_length=80)
    primary_contact: str | None = Field(default=None, max_length=240)
    contact_person: str | None = Field(default=None, max_length=120)
    next_action: str | None = Field(default=None, max_length=300)
    follow_up_date: str | None = Field(default=None, max_length=20)
    estimated_value_vnd: int | None = Field(default=None, ge=0, le=2_000_000_000)
    notes: str | None = Field(default=None, max_length=4000)
    log_note: str | None = Field(default=None, max_length=1000)
    log_channel: str = Field(default="note", pattern="^(call|zalo|email|meeting|demo|note)$")
    actor: str = Field(default="founder", min_length=1, max_length=64)

    @field_validator("follow_up_date")
    @classmethod
    def valid_follow_up_date(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if s and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            raise ValueError("Ngày hẹn follow-up phải đúng định dạng YYYY-MM-DD hoặc để trống")
        return s


class ReverseSheetRowEdit(BaseModel):
    """Only Founder-editable fields from 05_DATA_AND_CRM/CRM_FIELDS.md."""
    lead_id: str
    status: LeadStatus | None = None
    next_action: str | None = Field(default=None, max_length=300)
    niche: LeadNiche | None = None
    province: str | None = Field(default=None, max_length=80)
    extra: dict[str, Any] = Field(default_factory=dict)
