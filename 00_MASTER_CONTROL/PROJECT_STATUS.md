# Project Status

- Project: THIETKEVIP AI AGENCY
- Current Phase: **Phase 2 – Google Infrastructure (Verified!) + Phase 3 – AI Sales Engine (In progress: A02/WF01/WF02/WF03 & Sheets Sync Verified)**
- Current Milestone: M2.3 – Full Phase 2 Cloud Run + Firestore + Secret Manager + Logging + Workspace Live & Verified
- Last Updated: 2026-12-22
- Overall Status: **Verified (Phase 2 technical infrastructure) / In progress (Phase 3 WF04 & Phase 1 business sign-off)**

## Completed & Verified
- [x] **100% Agent Specs (11/11):** A00–A10 đã hoàn tất đầy đủ 14 mục theo Master Plan §11 trong `03_AI_AGENTS/`.
- [x] **Môi trường & Google Workspace B-207 (Verified):** Git `2.56.1`, Python `3.13.17`, Node `v26.15.0`, và 5/5 dịch vụ Workspace (Drive, Sheets CRM, Docs Audit, Gmail draft, Calendar `Asia/Ho_Chi_Minh`).
- [x] **GCP Project `thietkevip` (`493249363486`, Billing linked, Always Free prioritized) – Verified 2026-12-22:**
  - **7 APIs cốt lõi đã bật:** `firestore`, `run`, `secretmanager`, `pubsub`, `artifactregistry`, `cloudbuild`, `logging`.
  - **Firestore Native (`asia-southeast1`, `standard`, `freeTier: true`, PITR tắt):** kiểm thử sống R/W, idempotency, Approval Gate; đang lưu `agents/`, 3 lead B2B thật, 4 báo cáo audit thật.
  - **Pub/Sub:** 3 topic sự kiện (`tkv-lead-created`, `tkv-audit-completed`, `tkv-approval-decided`).
  - **IAM Least Privilege:** 3 Service Accounts (`sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research`) với quyền tối thiểu (`datastore.user`, `logging.logWriter`, `pubsub.publisher` có chọn lọc); quyền `secretAccessor` gắn riêng từng secret (`psi-api-key`).
  - **Secret Manager:** `psi-api-key` (version 1 đã nạp an toàn, file tạm đã xóa) + vỏ `gemini-api-key`.
  - **Cloud Run (`tkv-orchestrator`, `asia-southeast1`, revision `tkv-orchestrator-00001-4h7`):**
    - URL: `https://tkv-orchestrator-493249363486.asia-southeast1.run.app`
    - Cấu hình Always Free & bảo mật: `--no-allow-unauthenticated`, `--min-instances=0`, `--max-instances=3`, `--memory=512Mi`, `--cpu=1`, `--cpu-throttling`, chạy bằng `sa-tkv-orchestrator`, inject `PSI_API_KEY` từ Secret Manager.
    - Kiểm thử sống (`verify_cloud_run_live.py`): không xác thực → **`403`**; có ID token → `/health` `200 OK` (`storage_backend: "firestore"`), `/leads` trả 3 lead thật, `/dashboard/summary` trả 4 audit thật (Evidence E10).
  - **Cloud Logging:** đã kiểm chứng đọc log từ cả `tkv-orchestrator` app log và Cloud Run request log (Evidence E8, E11).
- [x] **Phase 3 AI Sales Engine Core (Verified):** A02 + WF02 + A03 v0.2 + đồng bộ hai chiều Firestore ↔ Sheets (`28/28` automated tests: 10 Node + 18 Python); pilot 3 doanh nghiệp B2B 3 ngành (`cokhitantai.com`, `lithaco.vn`, `sandecks.vn`) + full 13/13 trang `thietkevip.com` Mobile PSI.

## Pending Founder Actions (không chặn phát triển kỹ thuật tiếp theo)
- [ ] **Budget Alert (`P2-AC6`):** Khuyến nghị Founder tạo Budget Alert ($1/$5/$10/tháng) trên Billing Account `01F438-E50047-83179D` tại https://console.cloud.google.com/billing/01F438-E50047-83179D/budgets.
- [ ] **Phase 1 Business Sign-off:** Chốt `DEC-002`…`DEC-005` (gói Audit/Redesign & định vị hero) và gọi 5–10 khách hàng discovery.
- [ ] **`GEMINI_API_KEY` (`BLK-KEY-01`):** Nạp vào Secret Manager `gemini-api-key` khi muốn bật reasoning LLM của Google ADK (nhớ lưu ý `RISK-011` về quyền riêng tư Free Tier).

## Next Actions
1. Xây dựng **WF04 – Sales Proposal Generator (A04 + Google Docs + Gmail draft + Approval Gate)** và kiểm thử chạy thật trên lead có cơ hội cao nhất (`cokhitantai.com` – CLS 0,798, thiếu `<meta viewport>`).
2. Founder đặt Budget Alert trên Billing Account và chốt `DEC-002`…`DEC-005`.
3. Lên kế hoạch tối ưu Mobile LCP P0 (`TKV-04`) cho `thietkevip.com` (staging → duyệt → prod).

## Acceptance Status (`08_TESTING/ACCEPTANCE_TESTS.md`)
- Phase 2: **6/7 Verified** (`P2-AC1` IAM, `P2-AC2` Cloud Run deploy, `P2-AC3` Firestore R/W, `P2-AC4` Cloud Logging, `P2-AC5` Secret Manager, `P2-AC7` Workspace 5/5); còn 1 mục khuyến nghị do Founder thao tác trên Billing Console (`P2-AC6` Budget Alert).

## Evidence
- E1–E9: Xem các commit `4b7ae02`, `3afe97e`, `458ff80`, `e5bf4e7`.
- E10: `services/orchestrator/scripts/verify_cloud_run_live.py` (2026-12-22T08:16:56Z): `unauth_status_code: 403`, `/health` 200 (`firestore`), `/leads` count 3 (`cokhitantai.com`, `lithaco.vn`, `sandecks.vn`), `/dashboard/summary` `audits_recorded: 4`.
- E11: `gcloud logging read` cho `cloud_run_revision` `tkv-orchestrator` xác nhận log hoạt động.
