# Acceptance Tests

## Phase 1 – Business Foundation (MP §18)
| ID | Tiêu chí | Bằng chứng | Status |
|---|---|---|---|
| P1-AC1 | Phân khúc mục tiêu có bằng chứng | `MARKET_RESEARCH.md`, `DEC-003` | Needs Founder review (chờ 5–10 cuộc phỏng vấn) |
| P1-AC2 | Phạm vi & loại trừ dịch vụ được ghi | `SERVICE_PACKAGES.md` §1–3 | Needs Founder review |
| P1-AC3 | Giả định giá được ghi | `SERVICE_PACKAGES.md`, `MARKET_RESEARCH.md` §2 | Needs Founder review |
| P1-AC4 | Quy trình bán hàng được định nghĩa | `SALES_STRATEGY.md` | Needs Founder review |
| P1-AC5 | Backlog cải thiện `thietkevip.com` được ưu tiên từ audit thật | `THIETKEVIP_WEBSITE_AUDIT.md`, `thietkevip.com_site_mobile_2026-12-22.md` (13/13 trang + Mobile PSI) | **Verified (technical)**; chờ duyệt triển khai |
| P1-AC6 | Kiến trúc + 11/11 agent specs + backlog 90 ngày + risk register + security/API spec | `02_SYSTEM_ARCHITECTURE/*`, `03_AI_AGENTS/*` (11/11), `BACKLOG_90_DAYS.md`, `RISK_REGISTER.md` | **Implemented** (chờ Founder review) |

## Phase 2 – Google Infrastructure & Initial Runtime (MP §19)
| ID | Tiêu chí | Bằng chứng | Status |
|---|---|---|---|
| P2-AC1 | Authorized service chỉ truy cập tài nguyên cần thiết (least privilege IAM) | 3 SA (`sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research`) chỉ có quyền tối thiểu; `secretAccessor` gắn riêng lên `psi-api-key` (`SECURITY_TESTS.md`) | **Verified** |
| P2-AC2 | Test service (A00 Orchestrator) deploy thành công lên Cloud Run | `tkv-orchestrator-00001-4h7` (`asia-southeast1`), unauth `403`, auth `/health` `200`, `/leads` trả 3 lead Firestore (`verify_cloud_run_live.py`) | **Verified** |
| P2-AC3 | Firestore read/write tests pass | `projects/thietkevip/databases/(default)` (`asia-southeast1`, `freeTier: true`); `verify_gcp_live.py` + live Cloud Run `/leads` pass | **Verified** |
| P2-AC4 | Cloud Logging có log có cấu trúc | `gcloud logging read` đọc thành công cả `tkv-orchestrator` struct log và `cloud_run_revision` logs | **Verified** |
| P2-AC5 | Secrets không lộ trong code/Git/logs; Secret Manager hoạt động | `psi-api-key` v1 + `gemini-api-key` v2 (Free Tier `tkv-gemini-free-2026`) trong Secret Manager mount qua `--set-secrets`; file tạm đã xóa; `.gitignore` chặn secret | **Verified** |
| P2-AC6 | Cost alerts / budget controls cấu hình | Billing Account `01F438-E50047-83179D` đã gắn; Cloud Run đặt `min=0, max=3`, Firestore `freeTier=true`; khuyến nghị Founder đặt Budget Alert trên Console | Pending Founder Console action |
| P2-AC7 | Google Workspace integration (Drive, Docs, Sheets, Gmail draft, Calendar) | `08_TESTING/WORKFLOW_TEST_CASES.md`, `07_GOOGLE_WORKSPACE/*` | **Verified** (5/5 dịch vụ pass) |

## Phase 3 – AI Sales Engine (MP §20)
| ID | Tiêu chí | Bằng chứng | Status |
|---|---|---|---|
| P3-AC1 | Leads có `source_url` và `collected_at` bắt buộc | `crm_models.py` (422 nếu thiếu), 3/3 pilot leads | **Verified** |
| P3-AC2 | Duplicate detection hoạt động | `sha256(domain)`, `pytest::test_a02_01` | **Verified** |
| P3-AC3 | Audit findings có đầy đủ bằng chứng (8 trường, không bịa PSI) | 10/10 Node unit tests + 13 trang `thietkevip.com` + 3 DN 3 ngành | **Verified** |
| P3-AC4 | Proposal & GĐ1 Redesign Demo sinh từ dữ liệu đo thật | `pytest::test_wf04_01..03` + `test_stage1_demo.py` (8/8) + live pilot `cokhitantai.com` (`PROP-34bc41225e04` đã Founder duyệt `APR-34bc41225e04`; `DEMO-d8976c90c907` PSI Mobile `Perf 76→100`, `CLS 0.795→0.000`, Doc + Draft + Gate 1 `APR-912ea5f74092`) | **Verified** |
| P3-AC5 | External outreach bị kiểm soát bởi Approval Gate | `Approval Gate` cứng (`403`), 0 outreach gửi ra ngoài | **Verified** |
| P3-AC6 | CRM tích hợp Firestore ↔ Google Sheets | `sync_crm.py` + `pytest::test_crm_07` + live `Leads_CRM` | **Verified** |

## Phase 4–6 – Delivery, Operations & End-to-End Verification (MP §21–23)
| ID | Tiêu chí | Bằng chứng | Status |
|---|---|---|---|
| P4-AC1 | Sản xuất chỉ bắt đầu từ Brief đã duyệt & Design Freeze được ghi nhận | `pytest::test_e2e_wf05_to_wf09` (`409` nếu thiếu) + `PRJ-SIM-9a85e38be5` | **Verified** |
| P4-AC2 | WordPress staging chuẩn & cấm deploy Production không phép | `06_WEBSITE_PRODUCTION/wp-starter-theme/` + chặn URL prod (`403`) + `prod_deploy` Gate | **Verified (engine + starter)** |
| P5-AC1 | Onboarding & PM nhất quán, Change Request qua Approval Gate | WF05 Drive 5 cấp + Brief Doc + Gmail draft + WF06 `scope_change` Gate | **Verified** |
| P5-AC2 | QA độc lập phát hiện & retest lỗi; Maintenance báo cáo thật | `A09` block `A07` (`403`), `QA-01` fail → `QA-02` pass; WF10 đo sống HTTP/SSL/form | **Verified** |
| P6-AC1 | 3 audit đa ngành + mô phỏng E2E GĐ2–GĐ4 + GĐ1 Demo live + Kanban Control Center & Apps Script | `E2E_SIMULATION_REPORT.md`, `90_DAY_REVIEW.md`, Cloud Run `v0.7.0`, `CR-5ec74e61c1`, 5-tab Sheets sync + Apps Script Sidebar, **48/48 tests pass** (`10` Node + `38` Python) | **Verified** |
| P6-AC2 | Diễn tập Backup/Restore Firestore & nạp `GEMINI_API_KEY` | `GEMINI_API_KEY` v2 (Free Tier) đã nạp & verified; còn diễn tập Backup/Restore Firestore (`B-601`) | **Partial (Key Verified / Backup Pending)** |
