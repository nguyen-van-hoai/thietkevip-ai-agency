# Project Status

- Project: THIETKEVIP AI AGENCY
- Current Phase: **Phase 2 – Google Infrastructure (In progress: Firestore/PubSub/Logging/IAM Verified; Cloud Run & Secret Manager chờ gắn Billing Account)**
- Current Milestone: M2.2 – Live GCP Core Foundation (Always Free) Verified
- Last Updated: 2026-12-22
- Overall Status: **In progress**

## Completed & Verified
- [x] **Môi trường local & Workspace B-207 (Verified):** Git `2.56.1`, Node `v26.15.0`, Python `3.13.17`, `gcloud.cmd`, `PSI_API_KEY`, và 5/5 dịch vụ Google Workspace (Drive `1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln`, Sheets `1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw`, Docs `1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA`, Gmail draft `r-6077777170020629737`, Calendar `Asia/Ho_Chi_Minh`)
- [x] **Audit đầy đủ 13/13 trang `thietkevip.com` (Verified):** Mobile PSI 13/13 trang, 0 lỗi; A03 Audit Engine v0.2 pass 10/10 unit tests
- [x] **A00 Python Orchestrator v0.1 + `FirestoreStore` (Verified):** Python 3.13 + FastAPI `0.168.4` + Google ADK `2.17.1` + `google-cloud-firestore 2.34.3`; 11/11 pytest pass + live E2E WF03 pass
- [x] **GCP Project `thietkevip` (`493249363486`) – Các thành phần Always Free không cần Billing (Verified 2026-12-22):**
  - Đã bật 3 APIs: `firestore.googleapis.com`, `pubsub.googleapis.com`, `logging.googleapis.com`
  - **Firestore Native (`(default)`, `standard`, `asia-southeast1`, `freeTier: true`, PITR tắt):** Đã kiểm thử sống đọc/ghi, chống trùng `idempotency_key`, chặn Approval Gate (non-founder 403 → Founder unlock), và nạp `agents/A00`, `agents/A03` + bản ghi `audit_reports/8e61eda49ae98667` (Evidence E7)
  - **Pub/Sub:** Đã tạo 3 topic sự kiện `tkv-lead-created`, `tkv-audit-completed`, `tkv-approval-decided`
  - **IAM Least Privilege:** Đã tạo 3 Service Accounts (`sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research`) và gắn đúng quyền tối thiểu (`roles/datastore.user`, `roles/logging.logWriter`, và `roles/pubsub.publisher` cho orchestrator + sales-research; tuyệt đối không có Editor/Owner)
  - **Cloud Logging:** Đã ghi log JSON có cấu trúc vào `tkv-orchestrator` và đọc lại thành công qua `gcloud logging read` (Evidence E8)

## Blocked (Chờ hành động của Founder)
- [ ] **BLK-GCP-02 (Billing Account chưa gắn trên `thietkevip` / `493249363486`):** Google Cloud trả `UREQ_PROJECT_BILLING_NOT_FOUND` khi bật 4 API: `run.googleapis.com`, `secretmanager.googleapis.com`, `artifactregistry.googleapis.com`, `cloudbuild.googleapis.com`. **Hành động:** Founder gắn Billing Account tại https://console.cloud.google.com/billing/linkedaccount?project=thietkevip và đặt Budget Alert (vẫn chạy trong hạn mức Always Free).
- [ ] **BLK-KEY-01:** Chưa đặt `GEMINI_API_KEY` (cần cho reasoning LLM thật của Google ADK).
- [ ] **Phase 1 Business Sign-off:** Chờ Founder chốt `DEC-002`…`DEC-005` và 5–10 cuộc phỏng vấn customer discovery.

## Next Actions
1. Founder gắn Billing Account + tạo Budget Alert cho project `thietkevip` → báo lại để em bật ngay 4 API còn lại (`run`, `secretmanager`, `artifactregistry`, `cloudbuild`), nạp `psi-api-key` vào Secret Manager và deploy `tkv-orchestrator` lên Cloud Run (`asia-southeast1`, `--min-instances=0`, `--max-instances=3`, `--no-allow-unauthenticated`).
2. Founder xác nhận `DEC-002`…`DEC-005` (gói Audit/Redesign & định vị hero) và đặt `GEMINI_API_KEY` nếu muốn bật ADK LLM ngay.
3. Trong lúc chờ gắn Billing: có thể bắt đầu Phase 3 trên nền **Firestore thật + Workspace thật** (xây dựng A02 Lead Generation & WF02 Lead Scoring đồng bộ Firestore → Sheets).

## Acceptance Status (`08_TESTING/ACCEPTANCE_TESTS.md`)
- Phase 2: **Passed (Verified):** `P2-AC1` (IAM least privilege), `P2-AC3` (Firestore R/W), `P2-AC4` (Cloud Logging), `P2-AC7` (Google Workspace 5/5). **Blocked (chờ gắn Billing):** `P2-AC2` (Cloud Run deploy; local Verified), `P2-AC5` (Secret Manager; local Verified), `P2-AC6` (Budget Alert).

## Known Issues
- `thietkevip.com` có 12/13 trang Elementor Mobile LCP 4,8–5,2s (`RISK-009`, ưu tiên P0 `TKV-04`).
- Khi chạy Python local với ADC user creds có cảnh báo quota project (chỉ là warning local; trên Cloud Run dùng Workload Identity của `sa-tkv-orchestrator`).

## Evidence
- E1–E6: Xem lịch sử commit `4b7ae02` và `3afe97e`.
- E7: `services/orchestrator/scripts/verify_gcp_live.py` → `firestore_rw_pass: true, firestore_idempotency_pass: true, firestore_approval_gate_pass: true, audit_report_seeded: true, cloud_logging_written: true` (2026-12-22T07:56:39Z).
- E8: `gcloud logging read "logName:tkv-orchestrator" --project=thietkevip` → đọc lại đúng sự kiện `phase2.firestore_and_logging_verified` (`timestamp: 2026-12-22T07:56:44Z`).
