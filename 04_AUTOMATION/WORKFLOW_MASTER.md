# Workflow Master (v0.3)

| ID | Workflow | Trigger | Agents | Output | Gate Founder | Idempotency key | Phase | Status |
|---|---|---|---|---|---|---|---|---|
| WF01 | Lead Generation | API / Scheduler | A01, A02 | `companies`, `contacts`, `leads` (Firestore + Sheets) | Outreach | normalized domain | 3 | **Verified (unit + live Firestore/Sheets)** |
| WF02 | Lead Qualification | `lead.created` / API | A02, A00 | score 0–100 + class A/B/C/D | — | `lead_id`+version | 3 | **Verified (unit + live pilot)** |
| WF03 | Website Audit | Lead A/B / API | A03, A09 | `audit_report/v1` + Docs | Gửi khách | `url`+strategy+date | 3 | **Verified (10/10 + 13/13 + 3 ngành)** |
| WF04 | Sales Proposal | `audit.approved` | A04, A10 | Docs proposal + email nháp + Approval Gate | Báo giá & gửi | `audit_id`+version | 3 | **Verified (unit + live Docs/Gmail/Firestore)** |
| WF05 | Customer Onboarding | HĐ xác nhận | A10 | `customers`, `projects`, 7 milestones, Drive 5 cấp, Brief Doc, Gmail draft | Email onboarding | `contract_id` | 5 | **Verified (unit + E2E simulation)** |
| WF06 | Project Management | Sự kiện dự án | A00, A10 | Milestones, Change Request + Approval Gate (`scope_change`) | Change scope | `project_id`+cr | 5 | **Verified (unit + E2E simulation)** |
| WF07 | UX/UI Production | `brief_approved` | A05, A06 | Sitemap, Flow, Tokens, UX/UI Doc + `design_frozen` | Duyệt design | `project_id`+stage | 4 | **Verified (unit + E2E simulation)** |
| WF08 | WordPress Staging Dev | `design_frozen` | A07 | Staging build manifest + WP hardening starter pack | Production | `project_id`+build | 4 | **Verified (unit + E2E simulation)** |
| WF09 | QA & Delivery | `staging_ready` | A09 | QA defect/retest report + Approval Gate (`prod_deploy`) + Handover Doc | Release | `project_id`+build | 5 | **Verified (unit + E2E simulation)** |
| WF10 | Maintenance | API / Scheduler | A10, A09 | Live HTTP + TLS SSL expiry + `<form>` check → `maintenance_checks/` | Update rủi ro | `project_id`+url+period | 5 | **Verified (unit + live HTTP/SSL)** |

100% workflows (10/10) có đặc tả đầy đủ, xử lý lỗi, idempotency và kiểm thử tự động + kiểm chứng sống.
