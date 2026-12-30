"""Structured WebsiteBlueprint & Smart Prefilled Implementation Form (Stage 1 Demo -> Stage 2 Build).

Connects an approved Stage 1 Redesign Demo Pack cleanly to either:
  - `wordpress`  (WordPress B2B Starter + Child Theme + Admin Handover)
  - `custom_web` (Custom Static B2B Website + Verified Handover ZIP)

Design rules:
- Never fabricates company facts, phone numbers, certifications, or client logos.
- Clearly classifies form fields into 3 non-tech groups:
  1. `auto_filled`        (Đã tự điền từ Bản xem thử & Hồ sơ khách)
  2. `needs_confirmation` (Cần Giám đốc xác nhận nhanh)
  3. `needs_input`        (Cần bổ sung trước khi triển khai)
- Locks an immutable versioned `WebsiteBlueprint` snapshot in `website_blueprints`
  and uses an idempotent contract/key check so double-clicks never duplicate projects.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from pydantic import BaseModel, Field

from .crm_models import normalize_domain
from .delivery_service import (
    AdminAccessUpdateRequest,
    ImplementationType,
    OnboardRequest,
    PLACEHOLDER,
    resolve_demo_pack_html,
)
from .demo_service import DemoApproveVersionRequest
from .engine import NotFoundError
from .models import utc_now_iso
from .store import StateStore


class ApproveAndConfigureRequest(BaseModel):
    implementation_type: ImplementationType = ImplementationType.CUSTOM_WEB
    contract_id: str = Field(min_length=3, max_length=100)
    customer_name: str = Field(min_length=2, max_length=200)
    domain: str = Field(min_length=3, max_length=250)
    package_code: str = Field(default="RDS-1", max_length=30)
    price_vnd: int = Field(default=15_000_000, ge=0, le=5_000_000_000)
    contact_phone: str = Field(default="", max_length=80)
    contact_email: str = Field(default="", max_length=200)
    company_address: str = Field(default="", max_length=300)
    form_recipient_email: str = Field(default="", max_length=200)
    hosting_provider: str = Field(default="", max_length=200)
    domain_registrar: str = Field(default="", max_length=200)
    admin_email: str = Field(default="", max_length=200)
    management_mode: str = Field(default="", max_length=60)
    tech_stack: str = Field(default="", max_length=160)
    notes: str = Field(default="", max_length=1000)
    is_simulation: bool = False
    allow_duplicate_domain: bool = False
    provision_workspace: bool = False
    idempotency_key: str = Field(default="", max_length=200)


def extract_blueprint_from_demo_pack(
    pack: dict[str, Any],
    *,
    lead: Any | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Derive a structured, provenance-tracked WebsiteBlueprint from a Stage 1 Demo Pack."""
    ov = overrides or {}
    profile = pack.get("profile") or {}
    content = pack.get("content") or {}
    dom = str(pack.get("domain") or getattr(lead, "domain", "") or "").strip().lower()
    brand_name = (
        str(ov.get("customer_name") or "").strip()
        or str(content.get("brand_name") or "").strip()
        or str(getattr(lead, "company_name", "") or "").strip()
        or str(profile.get("site_name") or "").strip()
        or dom
    )

    phones = profile.get("phones") or []
    emails = profile.get("emails") or []
    zalo_list = profile.get("zalo") or []
    lead_contact = str(getattr(lead, "primary_contact", "") or "")
    lead_email_m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", lead_contact)
    lead_phone_m = re.search(r"(?:0|\+84)\d[\d\s.-]{7,13}", lead_contact)

    phone = (
        str(ov.get("contact_phone") or "").strip()
        or (str(phones[0]).strip() if phones else "")
        or (lead_phone_m.group(0).strip() if lead_phone_m else "")
    )
    email = (
        str(ov.get("contact_email") or "").strip()
        or (str(emails[0]).strip() if emails else "")
        or (lead_email_m.group(0).strip() if lead_email_m else "")
    )
    address = str(ov.get("company_address") or "").strip() or str(profile.get("address") or "").strip()
    zalo = str(zalo_list[0]).strip() if zalo_list else ""

    html_doc = resolve_demo_pack_html(pack)
    placeholder_count = html_doc.count(PLACEHOLDER) if html_doc else 0

    palette_map = {
        "navy": ("#0F3D6E", "#D97706"),
        "emerald": ("#065F46", "#D97706"),
        "slate": ("#1E293B", "#2563EB"),
        "crimson": ("#991B1B", "#D97706"),
        "teal": ("#0F766E", "#F59E0B"),
    }
    color_key = str(pack.get("color_override") or "").strip().lower()
    primary_color, accent_color = palette_map.get(color_key, ("#0F3D6E", "#D97706"))
    if color_key.startswith("#") and len(color_key) in (4, 7):
        primary_color = color_key

    nav_items = content.get("nav_items") or profile.get("nav") or [
        "Trang chủ", "Giới thiệu", "Sản phẩm / Dịch vụ", "Dự án", "Liên hệ",
    ]
    services = content.get("services") or content.get("products") or []
    pages = [
        {
            "id": "home",
            "slug": "/",
            "title": "Trang chủ",
            "sections": [
                {"type": "hero", "headline": str(content.get("hero_title") or brand_name)},
                {"type": "capabilities", "items_count": len(services) if isinstance(services, list) else 0},
                {"type": "contact_cta", "has_form": True},
            ],
        },
        {"id": "about", "slug": "/gioi-thieu", "title": "Giới thiệu năng lực", "sections": [{"type": "company_profile"}]},
        {"id": "catalog", "slug": "/san-pham", "title": "Sản phẩm & Dịch vụ", "sections": [{"type": "catalog_grid"}]},
        {"id": "projects", "slug": "/du-an", "title": "Dự án tiêu biểu", "sections": [{"type": "case_studies"}]},
        {"id": "contact", "slug": "/lien-he", "title": "Liên hệ & Báo giá", "sections": [{"type": "quote_form"}]},
    ]

    missing_info: list[dict[str, str]] = []
    if not phone:
        missing_info.append({"field": "contact_phone", "label": "Số điện thoại / Hotline doanh nghiệp", "severity": "recommended"})
    if not email:
        missing_info.append({"field": "contact_email", "label": "Email nhận yêu cầu báo giá", "severity": "required"})
    if not address:
        missing_info.append({"field": "company_address", "label": "Địa chỉ trụ sở / nhà xưởng", "severity": "recommended"})
    if placeholder_count > 0:
        missing_info.append({
            "field": "placeholders",
            "label": f"Còn {placeholder_count} vị trí chữ giữ chỗ {PLACEHOLDER} trên bản xem thử",
            "severity": "required_before_real_qa",
        })

    bp_digest = hashlib.sha256(f"{pack.get('id')}|{dom}|{pack.get('version', 1)}".encode("utf-8")).hexdigest()[:10]
    now = utc_now_iso()
    return {
        "id": f"BP-{bp_digest}",
        "schema_version": 1,
        "version": int(pack.get("version") or 1),
        "demo_pack_id": pack.get("id"),
        "lead_id": getattr(lead, "id", None) or pack.get("lead_id"),
        "domain": dom,
        "niche": pack.get("niche") or (getattr(lead, "niche", None).value if getattr(lead, "niche", None) else "san_xuat_b2b"),
        "company": {
            "name": brand_name,
            "phone": phone,
            "email": email,
            "address": address,
            "zalo": zalo,
            "verified_source": f"https://{dom}" if dom else "",
        },
        "brand": {
            "logo_url": str(profile.get("logo") or ""),
            "primary_color": primary_color,
            "accent_color": accent_color,
            "font_family": "Be Vietnam Pro, Inter, sans-serif",
            "layout_style": str(pack.get("layout_style") or "b2b_classic"),
            "nav_items": list(nav_items)[:7],
        },
        "pages": pages,
        "features": [
            "responsive_mobile_first",
            "seo_structured_headings",
            "lead_quote_form",
            "fast_static_assets",
        ],
        "placeholder_count": placeholder_count,
        "missing_information": missing_info,
        "evidence": [
            {
                "type": "stage1_demo_pack",
                "ref": pack.get("id"),
                "version": int(pack.get("version") or 1),
                "source_url": f"https://{dom}" if dom else "",
                "captured_at": pack.get("created_at") or now,
            }
        ],
        "created_at": now,
        "updated_at": now,
    }


def build_implementation_form(
    store: StateStore,
    *,
    pack_id: str,
    implementation_type: ImplementationType = ImplementationType.CUSTOM_WEB,
) -> dict[str, Any]:
    """Generate the 3-group Smart Implementation Form (auto_filled / needs_confirmation / needs_input)."""
    pack = store.get_demo_pack(pack_id)
    if pack is None:
        raise NotFoundError(f"Không tìm thấy Bản xem thử '{pack_id}'")

    dom = str(pack.get("domain") or "").strip().lower()
    lead = next((l for l in store.all_leads() if l.domain.lower() == dom), None)
    bp = extract_blueprint_from_demo_pack(pack, lead=lead)
    comp = bp["company"]
    today_compact = utc_now_iso()[:10].replace("-", "")
    slug = re.sub(r"[^A-Z0-9]", "", (dom.split(".")[0] if dom else "WEB").upper())[:8] or "WEB"
    default_contract = f"HD-{today_compact}-{slug}"
    is_custom = implementation_type == ImplementationType.CUSTOM_WEB

    auto_filled = [
        {"key": "customer_name", "label": "Tên doanh nghiệp", "value": comp["name"], "source": "Bản xem thử GĐ1"},
        {"key": "domain", "label": "Website chính thức", "value": dom, "source": "Hồ sơ khách hàng"},
        {"key": "source_demo_pack_id", "label": "Phiên bản Bản xem thử khóa triển khai", "value": f"{pack_id} (v{bp['version']})", "source": "GĐ1"},
        {"key": "package_code", "label": "Gói dịch vụ đề xuất", "value": "RDS-1", "source": "Mặc định B2B"},
        {"key": "price_vnd", "label": "Giá trị hợp đồng dự kiến", "value": int(getattr(lead, "estimated_value_vnd", 0) or 15_000_000), "source": "Hồ sơ Lead"},
        {
            "key": "tech_stack",
            "label": "Công nghệ & Hạ tầng",
            "value": "HTML/CSS tĩnh tối ưu tốc độ (Firebase Hosting / Cloud Run)" if is_custom else "WordPress + Astra Child Theme chuẩn B2B",
            "source": "Theo loại triển khai",
        },
        {"key": "pages_summary", "label": "Cấu trúc trang chính", "value": f"{len(bp['pages'])} trang ({', '.join(p['title'] for p in bp['pages'])})", "source": "Blueprint"},
    ]

    needs_confirmation = [
        {"key": "contact_phone", "label": "Hotline hiển thị trên web", "value": comp["phone"], "hint": "Xác nhận đúng số nghe máy kinh doanh"},
        {"key": "contact_email", "label": "Email công ty / nhận form báo giá", "value": comp["email"], "hint": "Form liên hệ sẽ gửi thông báo về email này"},
        {"key": "company_address", "label": "Địa chỉ công ty / nhà xưởng", "value": comp["address"], "hint": "Hiển thị ở chân trang & trang Liên hệ"},
        {
            "key": "management_mode",
            "label": "Hình thức quản trị sau bàn giao",
            "value": "agency_care_managed" if is_custom else "self_managed_wp",
            "hint": "Tự phát triển mặc định THIETKEVIP bảo trì; WordPress khách tự quản trị /wp-admin",
        },
    ]

    needs_input: list[dict[str, Any]] = [
        {"key": "contract_id", "label": "Mã hợp đồng / phiếu triển khai", "value": default_contract, "required": True},
        {
            "key": "hosting_provider",
            "label": "Nhà cung cấp Hosting" if not is_custom else "Nơi lưu trữ dự kiến",
            "value": "Firebase Hosting / Cloud Run" if is_custom else "",
            "required": False,
        },
        {"key": "domain_registrar", "label": "Nhà cung cấp Tên miền (Mắt Bão / Tenten / iNET…)", "value": "", "required": False},
    ]
    if not is_custom:
        needs_input.append({
            "key": "admin_email",
            "label": "Email cấp tài khoản quản trị WordPress (/wp-admin)",
            "value": comp["email"],
            "required": False,
        })

    return {
        "pack_id": pack_id,
        "demo_version": bp["version"],
        "demo_status": pack.get("status"),
        "implementation_type": implementation_type.value,
        "blueprint": bp,
        "groups": {
            "auto_filled": auto_filled,
            "needs_confirmation": needs_confirmation,
            "needs_input": needs_input,
        },
        "placeholder_count": bp["placeholder_count"],
        "missing_information": bp["missing_information"],
    }


def approve_demo_and_configure_project(
    pack_id: str,
    req: ApproveAndConfigureRequest,
    *,
    store: StateStore,
    demos: Any,
    delivery: Any,
) -> dict[str, Any]:
    """Approve Demo Pack (if needed), lock WebsiteBlueprint snapshot, and idempotently create Stage 2 Project."""
    pack = store.get_demo_pack(pack_id)
    if pack is None:
        raise NotFoundError(f"Không tìm thấy Bản xem thử '{pack_id}'")

    # Step 1: Approve this Demo version if not already approved
    if pack.get("status") != "approved_to_send":
        demos.approve_version(
            pack_id,
            DemoApproveVersionRequest(
                actor="founder",
                note=f"Duyệt bản mẫu & chốt loại triển khai: {req.implementation_type.value}",
            ),
        )
        pack = store.get_demo_pack(pack_id) or pack

    # Step 2: Lock immutable WebsiteBlueprint snapshot with confirmed form overrides
    dom = normalize_domain(req.domain or pack.get("domain") or "example.vn")
    lead = next((l for l in store.all_leads() if l.domain.lower() == dom.lower()), None)
    bp = extract_blueprint_from_demo_pack(
        pack,
        lead=lead,
        overrides={
            "customer_name": req.customer_name,
            "contact_phone": req.contact_phone,
            "contact_email": req.contact_email,
            "company_address": req.company_address,
        },
    )
    bp["implementation_type"] = req.implementation_type.value
    bp["form_snapshot"] = {
        "contract_id": req.contract_id.strip(),
        "package_code": req.package_code,
        "price_vnd": req.price_vnd,
        "form_recipient_email": (req.form_recipient_email or req.contact_email).strip(),
        "hosting_provider": req.hosting_provider.strip(),
        "domain_registrar": req.domain_registrar.strip(),
        "admin_email": (req.admin_email or req.contact_email).strip(),
        "management_mode": req.management_mode.strip() or (
            "agency_care_managed" if req.implementation_type == ImplementationType.CUSTOM_WEB else "self_managed_wp"
        ),
        "notes": req.notes.strip(),
        "confirmed_by": "founder",
        "confirmed_at": utc_now_iso(),
    }
    bp["approval"] = {
        "approved_by": "founder",
        "approved_at": utc_now_iso(),
        "demo_pack_id": pack_id,
        "demo_version": int(pack.get("version") or 1),
    }
    store.put_blueprint(bp["id"], bp)
    pack["blueprint_id"] = bp["id"]
    store.put_demo_pack(pack_id, pack)

    # Step 3: Idempotent Stage 2 onboarding linked to blueprint & demo pack
    ob_res = delivery.onboard_customer(
        OnboardRequest(
            contract_id=req.contract_id.strip(),
            customer_name=req.customer_name.strip(),
            domain=dom,
            package_code=req.package_code,
            implementation_type=req.implementation_type,
            source_demo_pack_id=pack_id if req.implementation_type == ImplementationType.CUSTOM_WEB else None,
            tech_stack=req.tech_stack.strip(),
            price_vnd=req.price_vnd,
            is_simulation=req.is_simulation,
            allow_duplicate_domain=req.allow_duplicate_domain,
            provision_workspace=req.provision_workspace,
        )
    )
    proj_id = ob_res["project"]["id"]
    proj = delivery.get_project(proj_id)
    proj.blueprint_id = bp["id"]
    proj.blueprint_version = int(bp["version"])
    proj.form_snapshot = dict(bp["form_snapshot"])
    store.put_project(proj)
    # Save initial non-secret admin access defaults so Handover Modal is pre-populated automatically
    mgmt_mode = bp["form_snapshot"]["management_mode"]
    default_pwd_method = "agency_managed" if mgmt_mode == "agency_care_managed" else "client_email_reset"
    proj = delivery.update_admin_access(
        proj_id,
        AdminAccessUpdateRequest(
            management_mode=mgmt_mode,
            admin_login_url="" if mgmt_mode == "agency_care_managed" else f"https://{dom}/wp-admin",
            admin_username=bp["form_snapshot"]["admin_email"],
            admin_email=bp["form_snapshot"]["admin_email"],
            password_delivery_method=default_pwd_method,
            hosting_provider=req.hosting_provider.strip(),
            domain_registrar=req.domain_registrar.strip(),
            notes=req.notes.strip(),
        ),
    )

    store.append_event({
        "timestamp": utc_now_iso(),
        "type": "blueprint.locked_and_configured",
        "severity": "info",
        "actor": "founder",
        "target_ref": proj_id,
        "details": f"blueprint={bp['id']}, pack={pack_id}, impl={req.implementation_type.value}, dedup={ob_res['deduplicated']}",
    })
    return {
        "deduplicated": ob_res["deduplicated"],
        "blueprint": bp,
        "project": proj.model_dump(),
    }
