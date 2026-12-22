# Project Status

- Project: THIETKEVIP AI AGENCY
- Current Phase: **Phase 1 (Pending Founder sign-off)** + **Phase 2 (Local foundation verified; GCP provisioning awaiting authorization)**
- Current Milestone: M2.1 – Local Orchestrator + Verified 13-page PSI Audit + Validated GCP Plan
- Last Updated: 2026-12-22
- Overall Status: **In progress**

## Completed & Verified
- [x] **Môi trường local (Verified):** Git `2.56.1` (commit `ca37a54`), Node `v26.15.0`, Python `3.13.17`, `gcloud.cmd` đăng nhập `vanhoai@gmail.com` + ADC, `PSI_API_KEY` hoạt động, 6 Workspace plugins đã kết nối (`gcalendar`, `gdocs`, `gdrive`, `gmail`, `gsheets`, `gslides`)
- [x] **Kiểm tra GCP project `thietkevip` (Verified):** 8 APIs đang bật (có `pagespeedonline.googleapis.com`, `gmail.googleapis.com`); 0 custom SA; 0 GCS bucket; Firestore / Cloud Run / Secret Manager / Pub/Sub đang tắt
- [x] **A03 Audit Engine v0.2 (Verified):** 10/10 unit test pass (`node --test`), hỗ trợ Core Web Vitals + quét đa trang theo sitemap
- [x] **Audit đầy đủ 13/13 trang `thietkevip.com` (Verified):** đo thật Mobile PageSpeed Insights trên cả 13/13 trang, 0 lỗi (Evidence E4)
- [x] **A00 Python Orchestrator v0.1 (Verified local):** Python 3.13 + FastAPI `0.168.4` + Google ADK `2.17.1`, state machine, idempotency, Approval Gate MP §9, chặn SSRF; **11/11 pytest pass** (đủ 10 kịch bản MP §26) + **live E2E WF03 test pass** (Evidence E5)
- [x] **Tích hợp Google Workspace B-207 (Verified):** Đã tạo và kiểm thử thật cả 5 dịch vụ: Drive (`THIETKEVIP_AI_AGENCY` + 4 thư mục con), Sheets (`THIETKEVIP_CRM_Dashboard` 3 tab + đọc lại), Docs (`AUDIT_thietkevip.com_2026-12-22`), Gmail (`create-draft` chỉ nháp, không gửi), Calendar (`readonly` múi giờ `Asia/Ho_Chi_Minh`) (Evidence E6)
- [x] **Bộ tài liệu kỹ thuật Phase 2 (Implemented):** `GOOGLE_CLOUD_ARCHITECTURE.md`, `SECURITY_ARCHITECTURE.md`, `API_SPECIFICATION.md`, `CRM_FIELDS.md`, `DATA_GOVERNANCE.md`, `ENVIRONMENT_SETUP.md`; đã kiểm chứng cú pháp 6 lệnh lá qua `gcloud help`

## In Progress
- [ ] Phase 1 Founder sign-off (DEC-002..DEC-005) & 5–10 cuộc phỏng vấn customer discovery

## Blocked (Chờ phê duyệt tường minh của Founder – MP §9 & §31.7)
- [ ] **BLK-GCP-01:** Xác nhận dùng project `thietkevip` hay tạo `thietkevip-dev`, và phê duyệt bật APIs + tạo Service Accounts/IAM + Firestore Native + Cloud Run (chi tiết trong `GOOGLE_CLOUD_ARCHITECTURE.md` §3)
- [ ] **BLK-GCP-02:** Xác nhận cấu hình Billing & trần ngân sách tháng (Budget Alert)
- [ ] **BLK-KEY-01:** Chưa có `GEMINI_API_KEY` (cần để chạy reasoning LLM thật của Google ADK)

## Next Actions
1. Founder xác nhận các quyết định mở (DEC-002..DEC-005, DEC-010), chọn GCP project và cho phép thực thi nhóm lệnh Phase 2 (`GOOGLE_CLOUD_ARCHITECTURE.md` §3).
2. Khi được phép: bật APIs, tạo Firestore Native (`asia-southeast1`), tạo 3 SA + IAM tối thiểu, nạp Secret Manager, deploy `tkv-orchestrator` lên Cloud Run và kiểm thử R/W Firestore + Cloud Logging.
3. Thực hiện customer discovery 5–10 doanh nghiệp theo `SALES_STRATEGY.md`.

## Acceptance Status (xem `08_TESTING/ACCEPTANCE_TESTS.md`)
- Phase 1: Technical audit (`P1-AC5`) đã **Verified (13/13 trang)**; các tiêu chí kinh doanh (`P1-AC1..AC4`, `P1-AC6`) đang **Needs Founder review**.
- Phase 2: Local Orchestrator & 10-scenario tests **Verified**; GCP infrastructure (`P2-AC1..AC6`) đang **Blocked** chờ phê duyệt.

## Known Issues
- **Xác nhận rủi ro RISK-009:** 12/13 trang Elementor trên `thietkevip.com` có Mobile LCP **4,8–5,2s** (Poor > 4,0s) trong khi trang thuần `/chinh-sach-quyen-rieng-tu/` chỉ **1,7s** → ưu tiên P0 (`TKV-04`).
- 11/13 trang thiếu `<form>`, 12/13 trang thiếu JSON-LD, 6/13 trang có 2 thẻ `<h1>`.
- `google-cloud-developer_developer-knowledge` MCP trả về `Forbidden` (đã dùng nguồn web chính thức thay thế).

## Evidence
- E1: Kiểm tra môi trường (2026-12-22): Git 2.56.1, Python 3.13.17, Node v26.15.0, gcloud `vanhoai@gmail.com` + ADC.
- E2: `10_REPORTS/evidence/E2_thietkevip_homepage_inspection.md`
- E3: Audit engine v0.2 unit tests: `node --test test/` → 10/10 pass (56 ms).
- E4: Full 13-page PSI Mobile audit: `10_REPORTS/evidence/audits/thietkevip.com_site_mobile_2026-12-22.md` (13/13 pages, 13/13 PSI, 0 errors).
- E5: Python Orchestrator: `pytest -v` → 11/11 pass (0.92 s) + live E2E `/workflows/wf03/audit` trên `https://thietkevip.com/lien-he/` → `needs_review`, `dedup_second_call: true`, PSI `{performance: 80, accessibility: 95, best-practices: 96, seo: 100}`.
- E6: Google Workspace B-207 (`08_TESTING/WORKFLOW_TEST_CASES.md`, `07_GOOGLE_WORKSPACE/*`): Drive root `1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln`, CRM Sheet `1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw`, Audit Doc `1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA`, Gmail Draft `r-6077777170020629737`, Calendar `Asia/Ho_Chi_Minh`.
