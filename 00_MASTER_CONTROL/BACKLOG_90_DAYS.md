# 90-Day Implementation Backlog (v0.3 – 4-Stage Model)

Bắt đầu: 2026-12-22 (Day 1). Owner: F = Founder, AI = AI Architect/agents.

| ID | Phase | Tuần | Task | Owner | Phụ thuộc | Acceptance | Status |
|---|---|---|---|---|---|---|---|
| B-101 | 1 | 1 | Nghiên cứu thị trường & đối thủ | AI | — | MARKET_RESEARCH có nguồn | Implemented |
| B-102 | 1 | 1 | ICP/persona | AI | B-101 | Có tiêu chí loại trừ | Implemented |
| B-103 | 1 | 1 | Audit `thietkevip.com` (13/13 trang + Mobile PSI) | AI | — | Báo cáo có evidence & CWV thật | **Verified (technical)** |
| B-104 | 1 | 1–2 | Gói dịch vụ & giá giả thuyết | AI/F | B-101 | Founder duyệt (DEC-002..005) | Needs review |
| B-105 | 1 | 1–2 | Customer discovery 5–10 cuộc | F | B-104 | Ghi chú phỏng vấn | Not started |
| B-106 | 1 | 2 | Kiến trúc hệ thống + 11 agent + Security + API spec | AI | — | Đủ bộ core docs MP §17 | Implemented |
| B-107 | 1 | 2 | Phase 1 review & Founder sign-off | F | all | Sign-off | Needs review |
| B-108 | 1 | 1 | Cài Git, init repo, `.gitignore`, commit | F/AI | — | `git log` sạch | **Verified** |
| B-201 | 2 | 3 | `gcloud auth login`, ADC, kiểm tra projects & API hiện hữu | F/AI | — | Đã inspect project `thietkevip` | **Verified** |
| B-202 | 2 | 3 | Chọn project (`thietkevip`), gắn Billing & cấu hình Always Free (+ Budget Alert) | F | B-201 | Project `thietkevip` đã gắn Billing; khuyến nghị đặt Budget Alert | **Verified (Billing linked)** |
| B-203 | 2 | 3 | Bật 7 APIs, tạo 3 SA cốt lõi & gắn IAM tối thiểu (`SECURITY_ARCHITECTURE.md`) | AI | B-202 | 7/7 APIs + 3 SAs + IAM & per-secret `secretAccessor` pass | **Verified** |
| B-204 | 2 | 3 | Tạo Firestore Native (`asia-southeast1`, `freeTier: true`) + R/W test + Cloud Logging | AI | B-203 | `verify_gcp_live.py` + `gcloud logging read` pass | **Verified** |
| B-205 | 2 | 4 | Secret Manager: `psi-api-key` (v1) + `gemini-api-key` (v2 Free Tier) | F/AI | B-203 | Mount `--set-secrets` thành công, ADK `/adk/reason` verified, không lộ secret | **Verified** |
| B-206 | 2 | 4 | Orchestrator A00 (Python 3.13 + ADK 2.17.1 + FirestoreStore) & deploy Cloud Run | AI | B-204 | Deployed `tkv-orchestrator-00001-4h7` (`asia-southeast1`), unauth `403`, auth `/health` + `/leads` `200` | **Verified** |
| B-207 | 2 | 4 | Workspace integration test (Drive/Docs/Sheets/Gmail draft/Calendar) | AI | B-107 | Drive+Sheets+Docs+Gmail draft+Calendar pass | **Verified** |
| B-301 | 3 | 5 | A01 + A02 + WF01 | AI | B-206 | A02 + WF01 (source_url, dedup, Nghị định 13) **Verified** (pilot 3 DN thật vào Firestore); A01 tự động hóa search chờ `GEMINI_API_KEY` | **In progress** |
| B-302 | 3 | 5 | WF02 scoring | AI | B-301 | Deterministic 0–100 + A/B/C/D + unit tests & live pilot pass | **Verified** |
| B-303 | 3 | 6 | A03 audit engine (HTML + PSI + sitemap) + WF03 | AI | B-206 | Core engine v0.2 **Verified (10/10 + 13/13 thietkevip + 3 ngành B2B)**; thiếu screenshot GCS & LLM UX | **In progress** |
| B-304 | 3 | 7 | WF04 proposal Docs + Gmail draft + Approval Gate (`final_quote`) | AI | B-303 | 3/3 pytest + live pilot `cokhitantai.com` (`PROP-34bc41225e04`, Docs + Gmail draft + `APR-34bc41225e04`) pass | **Verified** |
| B-305 | 3 | 7 | CRM view Sheets (đồng bộ hai chiều Firestore ↔ Sheets) | AI | B-301 | Push & Pull bảo vệ cột chỉ đọc + live sync `THIETKEVIP_CRM_Dashboard` pass | **Verified** |
| B-306 | 2–3 | 3–6 | TKV-01..07 cải thiện `thietkevip.com` (ưu tiên TKV-04 Mobile LCP) | AI/F | B-104 | Staging → Founder duyệt prod | Not started |
| B-401 | 4 | 9 | A04/A05/A06 + WF07 | AI | B-304 | Brief gate + UX/UI Doc + `design_frozen` (unit + E2E sim pass) | **Verified** |
| B-402 | 4 | 10 | A07 + WordPress staging pipeline + WF08 | AI | B-401 | Design Freeze gate + Staging manifest + `wp-starter-theme` hardening; chờ hosting staging thật cho dự án thương mại | **Verified (engine + starter)** |
| B-501 | 5 | 8 | WF05/WF06 onboarding & PM | AI | B-207 | Customer/Project/7 milestones + Drive 5 cấp + Brief Doc + CR Approval Gate pass | **Verified** |
| B-502 | 5 | 11 | A08/A09 + WF09 | AI | B-402 | Independent A09 QA (block A07 `403`) + Defect Fail→Retest Pass + `prod_deploy` Gate pass | **Verified** |
| B-503 | 5 | 12 | A10 + WF10 + Founder Control Center | AI | B-501 | Live HTTP/SSL/form checks (`MNT-*`) + Control Center `v0.5.0` live trên Cloud Run | **Verified** |
| B-601 | 6 | 13 | Test toàn bộ agent/workflow, security, backup/restore | AI | all | 48/48 tests + IAM/403/SSRF + Approval propagation + Gate 4 Verified; còn diễn tập Backup/Restore Firestore | **In progress** |
| B-602 | 6 | 13 | 3 audit đánh giá đa ngành + 1 mô phỏng end-to-end | AI/F | B-601 | 3 ngành B2B + `PRJ-SIM-9a85e38be5` (`10_REPORTS/E2E_SIMULATION_REPORT.md`) | **Verified** |
| B-603 | 6 | 13 | 90-day / MVP review, quyết định vận hành thương mại | F | B-602 | `10_REPORTS/90_DAY_REVIEW.md` sẵn sàng chờ Founder sign-off | Needs review |
| B-701 | 4-Stage | 1 | GĐ1 Redesign Demo Generator + Báo cáo so sánh đo thật (`WF11`) + sửa lan truyền Approval | AI | B-304 | `demo_service.py`, 8/8 unit tests + live pilot `cokhitantai.com` (`DEMO-d8976c90c907`, PSI `76→100`, Doc + Draft + Gate 1) | **Verified** |
| B-702 | 4-Stage | 2 | Control Center UI 4 cột Kanban (`v0.7.0`) + Google Sheets `CRM_Dashboard` & Apps Script Sidebar | AI | B-701 | Kanban 4 cột live trên Cloud Run `v0.7.0` + `CRM_Dashboard` 7 tabs + Apps Script `THIETKEVIP_CRM_AppsScript` verified | **Verified** |
| B-703 | 4-Stage | 2 | GĐ4 Change Request Loop (`WF12`) + đồng bộ đa tab Sheets tự động (`sync_crm.py`) | AI | B-701 | `change_request_service.py` + Gate 4 + `CR-5ec74e61c1` simulation (`returned_to_stage3: true`) + 5-tab Sheets sync pass; Scheduler OIDC trì hoãn tới khách thật | **Verified (Engine + Sim)** |
