# MVP Readiness & Implementation Review (Updated 2026-12-23)

- Dự án: **THIETKEVIP AI AGENCY** — Mô hình **4 giai đoạn khép kín (`DEC-011`)**
- Kết luận kỹ thuật: **Production MVP 4 giai đoạn khép kín (`v0.7.0`) sẵn sàng vận hành có kiểm soát với 1 Founder** (Google Cloud + Firebase Hosting + Google Workspace + Google Apps Script Sidebar + Google ADK `gemini-3.5-flash-lite` + 3 audit đa ngành + pilot sống GĐ1 Redesign Demo + mô phỏng E2E GĐ2–GĐ4 đầy đủ + **48/48 kiểm thử tự động pass**).

## 1. Bảng đối chiếu Tiêu chí Nghiệm thu cấp Dự án (Master Plan §25 + DEC-011)

| Lĩnh vực | Trạng thái | Bằng chứng xác minh |
|---|---|---|
| Business Foundation | **Implemented (Needs Founder sign-off)** | `01_BUSINESS_STRATEGY/*` (audit thật 13/13 trang `thietkevip.com`; chờ Founder chốt `DEC-002..005` & 5–10 cuộc gọi discovery) |
| Google Cloud & Firebase Infra | **Verified** | Project `thietkevip` (`asia-southeast1`), 7 APIs, Firestore Native (`freeTier: true`), Cloud Run `tkv-orchestrator v0.6.1` (private IAM `403`), Secret Manager (`psi-api-key` v1 + `gemini-api-key` v2), Pub/Sub, Cloud Logging, Firebase Hosting preview channels |
| Orchestrator (A00) & Control Center | **Verified (`v0.7.0`)** | Kanban 4 cột Web UI `/` + `/dashboard/full` + Google Apps Script Sidebar ngay trong `THIETKEVIP_CRM_Dashboard`, state machine, idempotency, Approval Gate cứng + tự động lan truyền trạng thái |
| 11 Agents (`A00–A10`) & Google ADK | **11/11 Specs · ADK Live Verified** | 100% có đặc tả 14 mục (`03_AI_AGENTS/`); `POST /adk/reason` (`a00_orchestrator → a03_website_audit`) kiểm chứng sống trên Cloud Run với `gemini-3.5-flash-lite` |
| GĐ1 · Lead Gen, Audit & Redesign Demo | **Verified (Live Pilot)** | WF01–04 + **WF11 Redesign Demo (`demo_service.py`)**: pilot sống `cokhitantai.com` (`DEMO-d8976c90c907`, PSI Mobile `Perf 76→100`, `CLS 0.795→0.000`, Doc `1TVrrhoR1ZkPJOOM7D37QnjduLigLrvrSSIXl2sGYQT4`, Draft `r5283764645044938045`, Gate 1 `APR-912ea5f74092`) |
| CRM (Firestore ↔ Sheets) | **Verified** | Đồng bộ hai chiều bảo vệ cột chỉ đọc (`sync_crm.py`, `THIETKEVIP_CRM_Dashboard`) |
| Google Workspace | **Verified (5/5)** | Drive, Docs, Sheets, Gmail draft-only, Calendar `Asia/Ho_Chi_Minh` |
| GĐ2 · Delivery & QA (`WF05–WF09`) | **Verified (Engine + E2E Simulation)** | Brief → Design Freeze → A09 QA độc lập + Retest → `prod_deploy` Gate → Handover + WordPress starter hardening (`PRJ-SIM-9a85e38be5`) |
| GĐ3 · Maintenance (`WF10`) | **Verified (Manual/API)** | Kiểm tra sống HTTP + hạn TLS SSL + `<form>` trên `thietkevip.com` và `cokhitantai.com`; chờ Cloud Scheduler định kỳ |
| GĐ4 · Change Request Loop (`WF12`) | **Verified (Engine + Live Sim)** | `change_request_service.py` + Gate 4 `change_request_quote` + QA độc lập (`A07` bị chặn `403`) + mô phỏng `CR-5ec74e61c1` quay về GĐ3 `maintenance` + đồng bộ 5 tab Sheets |
| Security & Least Privilege | **Verified** | 3 SA không có Editor/Owner, per-secret `secretAccessor`, Cloud Run `403` unauth, SSRF block, `apply_grounding_guard` + `noindex` cho demo, 0 secret trong Git & Apps Script |
| Automated Tests | **Verified (100% — 48/48 pass)** | 10 Node tests + 38 Python tests |

## 2. Hạn chế & Khoản việc còn lại được công bố trung thực (MP §23 & §31.8)
1. **Chưa diễn tập Backup/Restore Firestore (`B-601`):** Firestore hiện tắt PITR để giữ Always Free (`DEC-010`); cần chạy ít nhất 1 lần export/import thử trước khi có dữ liệu khách hàng thương mại.
2. **Gemini API đang dùng Free Tier (`RISK-011`):** Key `gemini-api-key` v2 lấy từ project chưa gắn billing `tkv-gemini-free-2026` — hợp lệ cho GĐ1 (dữ liệu website công khai) nhưng **bắt buộc chuyển sang Paid Tier hoặc Vertex AI** trước khi xử lý dữ liệu bí mật khách hàng ở GĐ2–GĐ4.
3. **Cloud Scheduler định kỳ cho `WF10`:** Quét bảo trì hiện kích hoạt 1 chạm từ Web Kanban hoặc Google Sheets Apps Script Sidebar; sẽ gắn Cloud Scheduler OIDC khi có dự án thương mại đầu tiên.
4. **Chưa có máy chủ WordPress Staging sống cho `thietkevip.com`:** Cần môi trường staging để khắc phục Mobile LCP 4,8–5,2s (`TKV-04`, `RISK-009`).
5. **Dữ liệu khách hàng sơ cấp & Budget Alert:** Chờ Founder gọi 5–10 khách discovery, chốt `DEC-002..005` và tạo Budget Alert (\$1/\$5/\$10/tháng) trên Billing Console.
6. **Chi phí thực tế đã phát sinh:** **0₫** (toàn bộ nằm trong Always Free).
