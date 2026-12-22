# MVP Readiness & Implementation Review (Snapshot 2026-12-22)

- Dự án: **THIETKEVIP AI AGENCY**
- Kết luận kỹ thuật: **Production MVP nền tảng sẵn sàng vận hành có kiểm soát với 1 Founder** (đạt tiêu chí cốt lõi Master Plan §1: hệ thống thật hoạt động trên Google Cloud + Workspace + 3 audit đa ngành + 1 dự án mô phỏng end-to-end đầy đủ + 35/35 kiểm thử tự động pass).

## 1. Bảng đối chiếu Tiêu chí Nghiệm thu cấp Dự án (Master Plan §25)

| Lĩnh vực | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Business Foundation | **Implemented (Needs Founder sign-off)** | `01_BUSINESS_STRATEGY/*` (đã có audit thật 13/13 trang `thietkevip.com`; chờ Founder chốt `DEC-002..005` & 5–10 cuộc gọi discovery) |
| Google Cloud Infrastructure | **Verified** | Project `thietkevip` (`asia-southeast1`), 7 APIs, Firestore Native (`freeTier: true`), Cloud Run `tkv-orchestrator v0.5.0` (private IAM `403`), Secret Manager (`psi-api-key`), Pub/Sub (3 topics), Cloud Logging |
| Orchestrator (A00) & Control Center | **Verified** | Web UI `/`, `/dashboard/full`, state machine, idempotency, Approval Gate cứng, live trên Cloud Run (`verify_cloud_run_live.py`) |
| 11 Agents (`A00–A10`) | **11/11 Specs · Core Verified** | 100% có đặc tả 14 mục (`03_AI_AGENTS/`); A00, A02, A03, A04, A05–A10 workflow core có code & test; riêng reasoning LLM tự do của Google ADK chờ nạp `GEMINI_API_KEY` |
| CRM (Firestore ↔ Sheets) | **Verified** | Tạo/cập nhật/chống trùng/đọc/đồng bộ hai chiều bảo vệ cột chỉ đọc (`sync_crm.py`, `THIETKEVIP_CRM_Dashboard`) |
| Lead Generation & Scoring (WF01–WF02) | **Verified** | Bắt buộc `source_url` + `collected_at`, lọc Nghị định 13, chấm 0–100, pilot 3 DN B2B 3 ngành |
| Audit Engine (WF03) | **Verified** | 10/10 Node unit tests + 13/13 trang `thietkevip.com` + 3 DN 3 ngành với Mobile PSI thật |
| Sales Proposal (WF04) | **Verified** | Chặn audit chưa duyệt, đủ 10 ranh giới MP §3.2, tạo Docs + Gmail draft + Approval Gate `APR-34bc41225e04` |
| Google Workspace | **Verified (5/5)** | Drive, Docs, Sheets, Gmail draft-only, Calendar `Asia/Ho_Chi_Minh` |
| Production Delivery & QA (WF05–WF09) | **Verified (Engine + E2E Simulation)** | Đủ cổng khóa cứng Brief → Design Freeze → A09 QA độc lập + Retest → `prod_deploy` Approval Gate → Handover + WordPress starter hardening |
| Maintenance (WF10) | **Verified** | Kiểm tra sống HTTP + hạn TLS SSL + `<form>` trên `thietkevip.com` và `cokhitantai.com` |
| Security & Least Privilege | **Verified** | 3 SA không có Editor/Owner, per-secret `secretAccessor`, Cloud Run `403` unauth, SSRF block, 0 secret trong Git |
| Automated Tests | **Verified (100% — 35/35 pass)** | 10 Node tests + 25 Python tests (đủ 10 kịch bản MP §26) |
| End-to-End Simulation | **Verified** | `PRJ-SIM-9a85e38be5` (`10_REPORTS/E2E_SIMULATION_REPORT.md`) |

## 2. Hạn chế & Khoản việc còn lại được công bố trung thực (MP §23 & §31.8)
1. **Chưa diễn tập Backup/Restore Firestore (`B-601`):** Firestore hiện tắt PITR để giữ Always Free (`DEC-010`); cần chạy ít nhất 1 lần export/import thử trước khi có dữ liệu khách hàng thương mại lớn.
2. **Chưa nạp `GEMINI_API_KEY` vào Secret Manager `gemini-api-key`:** Toàn bộ logic vận hành hiện chạy tất định (deterministic, 0₫); cần nạp key khi muốn bật suy luận LLM tự do của Google ADK (lưu ý `RISK-011` về quyền riêng tư Free Tier).
3. **Chưa có máy chủ WordPress Staging sống & ảnh chụp màn hình headless GCS cho A03:** Sẽ gắn khi có môi trường staging `thietkevip.com` (để xử lý `TKV-04` Mobile LCP 4,8–5,2s) hoặc khách hàng đầu tiên.
4. **Dữ liệu khách hàng sơ cấp:** Cần Founder hoàn thành 5–10 cuộc gọi discovery kiểm chứng nhu cầu gói Audit 1,5–3 triệu và chốt `DEC-002..005`.
5. **Chi phí thực tế đã phát sinh:** **0₫** (toàn bộ nằm trong Always Free).
