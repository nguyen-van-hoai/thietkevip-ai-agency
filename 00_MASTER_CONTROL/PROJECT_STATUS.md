# Project Status

- Project: THIETKEVIP AI AGENCY
- Operating Model: **Mô hình 4 giai đoạn khép kín (`DEC-011`)** — GĐ1 Tìm khách, Audit & Redesign Demo → GĐ2 Triển khai & Bàn giao → GĐ3 Quản lý & Bảo trì → GĐ4 Nâng cấp vòng lặp
- Current Phase: **4-Stage Closed-Loop Complete (`v0.11.0`) — Web Kanban + Multimodal/Google Sites Redesign + Version Approval Picker**
- Current Milestone: M6.5 – 4-Column Kanban Control Center, Google Sites Full-Page Embed Integration & Demo Version Approval Picker (`v0.11.0`)
- Last Updated: 2026-12-23
- Overall Status: **Verified (4-Stage Production MVP + Sheets CRM_Dashboard + Apps Script) / Pending Founder Business Sign-off & WP Staging**

## Completed & Verified
- [x] **Mô hình 4 giai đoạn khép kín (`DEC-011`, Verified 2026-12-23):**
  - Hợp nhất 10 workflow (`WF01–WF10`) vào 4 giai đoạn trong `04_AUTOMATION/WORKFLOW_MASTER.md`, rút còn **4 Approval Gates cứng (G1–G4)** và sửa lỗi lan truyền trạng thái khi Founder duyệt (`engine.py::_propagate_decision` tự động cập nhật `proposals`/`demo_packs` và `leads`).
  - **Stage 1 Redesign Demo Generator & Comparison Report (`app/demo_service.py`, `scripts/run_stage1_demo.py`, `RISK-013` mitigated):** trích xuất nội dung công khai → Gemini (`gemini-3.5-flash-lite`) viết lại copy + `apply_grounding_guard` chặn claim không có trong nguồn + thay chỗ thiếu bằng `[Cần khách cung cấp]` → render HTML/CSS tĩnh mobile-first (`noindex`, không copy ảnh gốc) → deploy Firebase Hosting preview channel (hết hạn 30 ngày, `X-Robots-Tag: noindex`) → đo lại bằng chính Audit Engine + Google PSI → xuất Báo cáo so sánh Google Docs + Gmail Draft (chỉ nháp) + mở **Gate 1 (`send_redesign_demo`)**.
  - **Pilot sống GĐ1 trên `cokhitantai.com` (`DEMO-d8976c90c907`, Evidence E14):**
    - Demo live (noindex, 30 ngày): `https://thietkevip--d-d8976c90-d7b124-0w0231di.web.app/`
    - Google PSI Mobile đo thật trên cùng công cụ: **Performance 76 → 100 (+24)**, **Accessibility 72 → 100 (+28)**, **Best Practices 85 → 100 (+15)**, **LCP 1.58s → 0.78s**, **CLS 0.795 (Poor) → 0.000**; khắc phục **7/8** nhóm lỗi (`A11Y-IMG-ALT`, `A11Y-LANG`, `CWV-CLS-POOR`, `MOB-VIEWPORT`, `PERF-SCRIPTS`, `SEO-H1-MISSING`, `SEO-SCHEMA`), còn lại 1 mục low (`SEO-CANONICAL` dành cho domain chính thức), điểm SEO demo 60 do chủ đích `noindex` (được công bố rõ).
    - Báo cáo so sánh Google Doc (`03_PROPOSALS/`): `1TVrrhoR1ZkPJOOM7D37QnjduLigLrvrSSIXl2sGYQT4` · Gmail Draft (nội bộ `vanhoai@gmail.com`): `r5283764645044938045` · Gate 1 chờ Founder duyệt: `APR-912ea5f74092`.
- [x] **Bước 3–4 Mô hình 4 giai đoạn (`v0.7.0`, Verified 2026-12-23, Evidence E15):**
  - **Founder Control Center Kanban 4 cột (`app/static/index.html`, Cloud Run `v0.7.0`):** Hiển thị trực tiếp 4 cột giai đoạn (`GĐ1 Demo/Lead → GĐ2 Triển khai → GĐ3 Bảo trì ⇄ GĐ4 Nâng cấp`), nút quét bảo trì sống 1 chạm, form tạo CR GĐ4, nút duyệt Gate G1–G4 và các nút chuyển bước triển khai/QA/bàn giao.
  - **Vòng lặp GĐ4 Change Request (`WF12`, `app/change_request_service.py`):** Collection Firestore `change_requests/`, tính báo giá tự động (`0 ₫` trong gói cho lỗi/sửa nhỏ ≤ 1.5h hoặc `500.000 ₫/giờ`), khóa cứng Gate 4 (`change_request_quote`), chặn tự QA (`A07 → 403`), sau khi `A09`/Founder duyệt QA tự đưa dự án quay về GĐ3 `maintenance`. Đã chạy mô phỏng sống **`CR-5ec74e61c1`** trên `PRJ-SIM-9a85e38be5` (`gate4_blocked: true`, `self_qa_blocked: true`, `returned_to_stage3: true`).
  - **Google Sheets `CRM_Dashboard` + Google Apps Script Sidebar + Đồng bộ đa tab tự động (`sheets_sync.py`):** Dựng tab tổng quan `CRM_Dashboard` (vị trí đầu tiên, 100% công thức động + biểu đồ 4 giai đoạn + PDF verified), gắn bộ Apps Script `THIETKEVIP_CRM_AppsScript` (`07_GOOGLE_WORKSPACE/apps_script/`) có menu **`🚀 THIETKEVIP Agency`** & Sidebar 4 tab đã xác minh sống, và mở rộng `sync_crm.py` / `POST /crm/sync-all` đẩy tự động cả 5 tab (`Leads_CRM`, `Demo_Packs`, `Maintenance`, `Change_Requests`, `Approval_Inbox`).
  - **Chức năng Thiết kế lại bản Demo đa phương thức, Tích hợp Google Sites & Chọn phiên bản Phê duyệt (`v0.11.0`, Verified 2026-12-23):** Modal **`🔄 Thiết kế lại Demo`** hỗ trợ dán ảnh mẫu (**`Ctrl+V`**), tự trích xuất & cache ảnh thật từ web gốc (21 ảnh thật trên `cokhitantai.com`), và **tự động giải mã `data-code` của Google Sites `Full-page embed` (`sites.google.com/view/...`)** lấy đầy đủ Google Fonts, Tailwind config, `.bg-tech-grid`, Lucide icons và cấu trúc Hero/Section để AI sinh HTML5 + Tailwind tùy biến theo đúng hệ thiết kế mẫu (kèm nút **📋 Copy HTML Google Sites** để dán ngược vào Google Sites). Đã xác minh trực quan sống bản **`DEMO-adce926101ff` (`v7`)** clone đúng hệ thiết kế `fomecodemo` với 14/14 ảnh thật từ `cokhitantai.com`, 20 icon Lucide và 0 rò rỉ thương hiệu mẫu. Bổ sung `POST /stage1/demo-packs/{pack_id}/approve` + dropdown chọn phiên bản (`v1..vN`) ngay trong Hộp thư Phê duyệt Gate 1 và nút **`✓ Chọn duyệt v{N}`** trên từng thẻ Demo.
  - **Kiểm thử tự động:** **52/52 tests pass** (`10` Node + `42` Python).
- [x] **100% Agent Specs (11/11):** A00–A10 đã hoàn tất đầy đủ 14 mục theo Master Plan §11 trong `03_AI_AGENTS/`.
- [x] **Môi trường & Google Workspace B-207 (Verified):** Git `2.56.1`, Python `3.13.17`, Node `v26.15.0`, và 5/5 dịch vụ Workspace (Drive, Sheets CRM, Docs Audit, Gmail draft, Calendar `Asia/Ho_Chi_Minh`).
- [x] **GCP & Firebase Project `thietkevip` (`493249363486`, Billing linked, Always Free prioritized) – Verified:**
  - **7 APIs cốt lõi + Firebase Hosting:** `firestore`, `run`, `secretmanager`, `pubsub`, `artifactregistry`, `cloudbuild`, `logging` + Firebase project `thietkevip` (Hosting preview channels).
  - **Firestore Native (`asia-southeast1`, `standard`, `freeTier: true`, PITR tắt):** đang lưu `agents/`, 3 lead B2B thật (`cokhitantai.com` đã sang `proposal`), `audit_reports/`, `demo_packs/DEMO-d8976c90c907`, `proposals/PROP-34bc41225e04` (`approved`), `approvals/` (`APR-34bc41225e04` đã duyệt, `APR-912ea5f74092` đang `pending`), dự án mô phỏng `PRJ-SIM-9a85e38be5`, `maintenance_checks/`.
  - **Pub/Sub & IAM Least Privilege:** 3 topics (`tkv-lead-created`, `tkv-audit-completed`, `tkv-approval-decided`); 3 Service Accounts không có Editor/Owner; `secretAccessor` gắn riêng từng secret.
  - **Secret Manager:** `psi-api-key` (v1) + `gemini-api-key` (**v2** Free Tier từ project không gắn billing `tkv-gemini-free-2026`, chỉ dùng cho dữ liệu công khai theo `RISK-011`).
  - **Google ADK LLM Reasoning (`v0.6.0`, Verified 2026-12-22):** `POST /adk/reason` (`a00_orchestrator → a03_website_audit → audit_website_tool`, `gemini-3.5-flash-lite`) đã kiểm chứng sống cả local lẫn Cloud Run.
  - **Cloud Run (`tkv-orchestrator`, `asia-southeast1`, `v0.11.0`, revision `tkv-orchestrator-00018-skz`):** `https://tkv-orchestrator-493249363486.asia-southeast1.run.app`, private IAM (`403` unauth), `min=0`, `max=3`, `512Mi`, `1 vCPU`, `--cpu-throttling`, chạy bằng `sa-tkv-orchestrator`, mount `PSI_API_KEY` + `GEMINI_API_KEY`.
- [x] **Founder Control Center Web UI & Automated Tests:** Giao diện `/`, `/dashboard/full`, API `/stage1/demo-packs` (+ `/redesign`, `/approve` & `/preview`), **52/52 automated tests pass** (`10` Node + `42` Python).
- [x] **GĐ2–GĐ3 Delivery, QA, Maintenance (`WF05–WF10`) & E2E Simulation (Verified 2026-12-22):** `PRJ-SIM-9a85e38be5` (`7/7` milestones, Drive 5 cấp, 3 Docs, Gmail draft, QA Round 1 Fail → Round 2 Pass, `prod_deploy` gate, WF10 live HTTP/SSL check).
- [x] **WF04 Proposal Pilot (Verified & Approved):** `PROP-34bc41225e04` (`cokhitantai.com`, `RDS-1`, 15.000.000 ₫) đã được Founder duyệt qua Control Center (`APR-34bc41225e04`, 2026-12-22T09:25Z); Gmail draft `r-4842552334680251895` chưa gửi ra ngoài.

## Pending Founder Actions
- [ ] **Duyệt Gate 1 (`APR-912ea5f74092`):** Mở demo `cokhitantai.com` + Google Doc báo cáo so sánh, sau đó duyệt hoặc từ chối trên Founder Control Center (`http://127.0.0.1:8080`).
- [ ] **Budget Alert (`P2-AC6`):** Tạo Budget Alert (\$1/\$5/\$10/tháng) trên Billing Account `01F438-E50047-83179D` tại https://console.cloud.google.com/billing/01F438-E50047-83179D/budgets.
- [ ] **Phase 1 Business Sign-off:** Chốt `DEC-002`…`DEC-005` và gọi 5–10 khách hàng discovery.

## Next Actions
1. **Duyệt Gate 1 (`APR-912ea5f74092`)**, chốt `DEC-002..005`, và đặt Budget Alert (\$1/\$5/\$10/tháng) trên Billing Console.
2. Diễn tập Backup/Restore Firestore (`B-601`) và thiết lập Cloud Scheduler OIDC định kỳ cho `WF10` khi có dự án thương mại đầu tiên.
3. Tối ưu Mobile LCP P0 (`TKV-04`, `RISK-009`) cho `thietkevip.com` khi có môi trường WordPress staging.

## Evidence
- E1–E13: Xem các commit `4b7ae02`…`f75102c` (`10_REPORTS/E2E_SIMULATION_REPORT.md`, `10_REPORTS/90_DAY_REVIEW.md`).
- E14 (2026-12-23): `scripts/run_stage1_demo.py` → `DEMO-d8976c90c907`, live URL `https://thietkevip--d-d8976c90-d7b124-0w0231di.web.app/`, PSI Mobile `Perf 76→100`, `CLS 0.795→0.000`, Google Doc `1TVrrhoR1ZkPJOOM7D37QnjduLigLrvrSSIXl2sGYQT4`, Gmail draft `r5283764645044938045`, Gate 1 `APR-912ea5f74092`.
- E15 (2026-12-23): `scripts/run_stage4_cr_sim.py` → `CR-5ec74e61c1` (`PRJ-SIM-9a85e38be5`, Gate 4 `APR-cfcbf119f98f`, `gate4_blocked: true`, `self_qa_blocked: true`, `final_status: done`, `returned_to_stage3: true`); `sync_all_4stage_tabs_to_gsheets_cli` synced 5 tabs (`Leads_CRM:4`, `Demo_Packs:1`, `Maintenance:2`, `Change_Requests:1`, `Approval_Inbox:9`); Google Apps Script `THIETKEVIP_CRM_AppsScript` Sidebar verified live; Cloud Run `v0.7.0` verified; **48/48 automated tests pass** (`10` Node + `38` Python).
