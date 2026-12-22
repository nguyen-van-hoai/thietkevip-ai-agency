# Project Status

- Project: THIETKEVIP AI AGENCY
- Current Phase: **MVP Core Complete (Phase 2–5 WF01–WF10 + E2E Simulation + Founder Control Center v0.5.0 Verified)**
- Current Milestone: M6.1 – End-to-End Customer Project Simulation (`PRJ-SIM-9a85e38be5`) & Live Cloud Run v0.5.0 Verified
- Last Updated: 2026-12-22
- Overall Status: **Verified (Production MVP Core) / Pending Founder Business Sign-off & Staging WP**

## Completed & Verified
- [x] **100% Agent Specs (11/11):** A00–A10 đã hoàn tất đầy đủ 14 mục theo Master Plan §11 trong `03_AI_AGENTS/`.
- [x] **Môi trường & Google Workspace B-207 (Verified):** Git `2.56.1`, Python `3.13.17`, Node `v26.15.0`, và 5/5 dịch vụ Workspace (Drive, Sheets CRM, Docs Audit, Gmail draft, Calendar `Asia/Ho_Chi_Minh`).
- [x] **GCP Project `thietkevip` (`493249363486`, Billing linked, Always Free prioritized) – Verified 2026-12-22:**
  - **7 APIs cốt lõi đã bật:** `firestore`, `run`, `secretmanager`, `pubsub`, `artifactregistry`, `cloudbuild`, `logging`.
  - **Firestore Native (`asia-southeast1`, `standard`, `freeTier: true`, PITR tắt):** kiểm thử sống R/W, idempotency, Approval Gate; đang lưu `agents/`, 3 lead B2B thật, 4 báo cáo audit thật.
  - **Pub/Sub:** 3 topic sự kiện (`tkv-lead-created`, `tkv-audit-completed`, `tkv-approval-decided`).
  - **IAM Least Privilege:** 3 Service Accounts (`sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research`) với quyền tối thiểu (`datastore.user`, `logging.logWriter`, `pubsub.publisher` có chọn lọc); quyền `secretAccessor` gắn riêng từng secret (`psi-api-key`).
  - **Secret Manager:** `psi-api-key` (version 1 đã nạp an toàn, file tạm đã xóa) + `gemini-api-key` (**version 2** Free Tier từ project không gắn billing `tkv-gemini-free-2026`, file tạm đã xóa, cấp `secretAccessor` riêng cho `sa-tkv-orchestrator`).
  - **Google ADK LLM Reasoning (`v0.6.0`, Verified 2026-12-22):** `POST /adk/reason` chạy phân cấp `a00_orchestrator → a03_website_audit → audit_website_tool` bằng `gemini-3.5-flash-lite`, đã kiểm chứng sống cả local lẫn Cloud Run với `PSI_API_KEY` + `GEMINI_API_KEY` từ Secret Manager.
  - **Cloud Run (`tkv-orchestrator`, `asia-southeast1`, revision `tkv-orchestrator-00001-4h7`):**
    - URL: `https://tkv-orchestrator-493249363486.asia-southeast1.run.app`
    - Cấu hình Always Free & bảo mật: `--no-allow-unauthenticated`, `--min-instances=0`, `--max-instances=3`, `--memory=512Mi`, `--cpu=1`, `--cpu-throttling`, chạy bằng `sa-tkv-orchestrator`, inject `PSI_API_KEY` từ Secret Manager.
    - Kiểm thử sống (`verify_cloud_run_live.py`): không xác thực → **`403`**; có ID token → `/health` `200 OK` (`storage_backend: "firestore"`), `/leads` trả 3 lead thật, `/dashboard/summary` trả 4 audit thật (Evidence E10).
  - **Cloud Logging:** đã kiểm chứng đọc log từ cả `tkv-orchestrator` app log và Cloud Run request log (Evidence E8, E11).
- [x] **Founder Control Center Web UI (`v0.5.0`, Verified trên Cloud Run `tkv-orchestrator-00004-nfn`):** Giao diện quản trị trực tiếp trên Cloud Run (`/`, `/dashboard/full`), bảo vệ bằng Cloud Run IAM (`403` khi chưa xác thực), hiển thị dữ liệu sống từ Firestore (Business, AI Operations, Production Projects + Milestones, Live Maintenance Checks, Financial — tách rõ `live_projects: 0` vs `simulation_projects: 1`), có nút bấm duyệt/từ chối `Approval_Inbox`, duyệt Audit và sinh Proposal WF04; **35/35 automated tests pass** (`10` Node + `25` Python).
- [x] **Phase 4–5 Delivery, QA, Maintenance (WF05–WF10) & Dự án mô phỏng End-to-End (Verified 2026-12-22):**
  - Mã nguồn: `delivery_service.py`, `maintenance_service.py`, `06_WEBSITE_PRODUCTION/wp-starter-theme/`.
  - Dự án mô phỏng **`PRJ-SIM-9a85e38be5`** (`[SIMULATION] Cơ khí Tấn Tài`): hoàn tất **7/7 milestones**, cây Drive 5 cấp (`1IWLlpBwgAbCe0ysXkS1vIiLHJKcWpzvB`), 3 Google Docs (`Brief`, `UX/UI Spec`, `Handover`), Gmail Onboarding draft (`r2023341271400151733`), kiểm thử WF06 Change Request gate, WF09 QA Round 1 Fail → Round 2 Retest Pass → Approval Gate `prod_deploy` (`APR-73ae78abe537`), và WF10 đo sống HTTP + hạn TLS SSL (`thietkevip.com` 91 ms / 56 ngày; `cokhitantai.com` 710 ms / 37 ngày) (Evidence E13, `10_REPORTS/E2E_SIMULATION_REPORT.md`, `10_REPORTS/90_DAY_REVIEW.md`).
- [x] **Phase 3 AI Sales Engine ĐẦY ĐỦ WF01–WF04 (Verified):**
  - A02 + WF01 + WF02 + A03 v0.2 + đồng bộ hai chiều Firestore ↔ Sheets (`31/31` automated tests: 10 Node + 21 Python).
  - **WF04 Sales Proposal Generator (A04):** Chặn báo giá khi audit chưa được A09/Founder duyệt (`409`), chặn tự duyệt audit (`403`), công thức định giá chuẩn + đủ 10 ranh giới dịch vụ MP §3.2, tạo Google Docs vào `03_PROPOSALS/`, tạo bản nháp Gmail (chỉ nháp) và khóa cứng **Approval Gate (`final_quote`)**.
  - **Pilot chạy thật WF04 trên `cokhitantai.com`:** Audit `3a5c61422a215866` được `A09` duyệt → sinh `PROP-34bc41225e04` (`RDS-1`, 15.000.000 ₫), Google Docs `15UOVYC0HMOooAKQhmhLIAm4ItJa8gGD65PXUTrRg5_I`, Gmail draft `r-4842552334680251895`, Approval Gate `APR-34bc41225e04` (`pending` trên Firestore & Sheets), chống trùng lần 2 `dedup_second_call: true` (Evidence E12).

## Pending Founder Actions (không chặn phát triển kỹ thuật tiếp theo)
- [ ] **Budget Alert (`P2-AC6`):** Khuyến nghị Founder tạo Budget Alert ($1/$5/$10/tháng) trên Billing Account `01F438-E50047-83179D` tại https://console.cloud.google.com/billing/01F438-E50047-83179D/budgets.
- [ ] **Phase 1 Business Sign-off:** Chốt `DEC-002`…`DEC-005` (gói Audit/Redesign & định vị hero) và gọi 5–10 khách hàng discovery.
- [x] **`GEMINI_API_KEY` (`BLK-KEY-01`):** Đã nạp Free Tier key (từ project chưa gắn billing `tkv-gemini-free-2026`) làm version 2 vào Secret Manager `gemini-api-key` và bật `POST /adk/reason` trên Cloud Run (`gemini-3.5-flash-lite`). *(Lưu ý `RISK-011`: chỉ dùng Free Tier cho thử nghiệm nội bộ/dữ liệu công khai; Phase 4+ với dữ liệu mật khách hàng cần chuyển sang Paid Tier hoặc Vertex AI).*

## Next Actions
1. Founder rà soát & quyết định `APR-34bc41225e04` (báo giá `cokhitantai.com`), chốt `DEC-002`…`DEC-005` và hoàn tất Budget Alert trên Billing Console.
2. Chuyển sang **Phase 4 – AI Production Engine** (`A05–A07`, `WF07 UX/UI Production`, `WF08 WordPress Staging Standards`).
3. Triển khai tối ưu Mobile LCP P0 (`TKV-04`) cho `thietkevip.com` khi có môi trường staging.

## Acceptance Status (`08_TESTING/ACCEPTANCE_TESTS.md`)
- Phase 2: **6/7 Verified** (`P2-AC1` IAM, `P2-AC2` Cloud Run deploy, `P2-AC3` Firestore R/W, `P2-AC4` Cloud Logging, `P2-AC5` Secret Manager, `P2-AC7` Workspace 5/5); còn 1 mục khuyến nghị do Founder thao tác trên Billing Console (`P2-AC6` Budget Alert).

## Evidence
- E1–E9: Xem các commit `4b7ae02`, `3afe97e`, `458ff80`, `e5bf4e7`.
- E10: `services/orchestrator/scripts/verify_cloud_run_live.py` (2026-12-22T08:16:56Z): `unauth_status_code: 403`, `/health` 200 (`firestore`), `/leads` count 3 (`cokhitantai.com`, `lithaco.vn`, `sandecks.vn`), `/dashboard/summary` `audits_recorded: 4`.
- E11: `gcloud logging read` cho `cloud_run_revision` `tkv-orchestrator` xác nhận log hoạt động.
- E12: `scripts/run_wf04_pilot.py` (2026-12-22): `PROP-34bc41225e04` (`cokhitantai.com`, `RDS-1`, 15.000.000 ₫), Docs `15UOVYC0HMOooAKQhmhLIAm4ItJa8gGD65PXUTrRg5_I` trong `03_PROPOSALS/`, Gmail draft `r-4842552334680251895`, Approval `APR-34bc41225e04`, `dedup_second_call: true`; `pytest -v` → 21/21 pass.
- E13: `scripts/run_e2e_simulation.py` & `verify_cloud_run_live.py` (2026-12-22): `PRJ-SIM-9a85e38be5` (`7/7` milestones, stage `maintenance`), Drive `1IWLlpBwgAbCe0ysXkS1vIiLHJKcWpzvB`, 3 Docs + Draft, WF10 live HTTP/SSL (`MNT-e4d69cb75f2d`, `MNT-bde34f272e77`), Cloud Run `v0.5.0` `unauth 403` / `auth 200`; tổng 35/35 automated tests pass (`10` Node + `25` Python).
