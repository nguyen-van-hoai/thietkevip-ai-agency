# Acceptance Tests

## Phase 1 – Business Foundation (MP §18)
| ID | Tiêu chí | Bằng chứng | Status |
|---|---|---|---|
| P1-AC1 | Phân khúc mục tiêu có bằng chứng | `MARKET_RESEARCH.md`, `DEC-003` | Needs Founder review (chờ 5–10 cuộc phỏng vấn) |
| P1-AC2 | Phạm vi & loại trừ dịch vụ được ghi | `SERVICE_PACKAGES.md` §1–3 | Needs Founder review |
| P1-AC3 | Giả định giá được ghi | `SERVICE_PACKAGES.md`, `MARKET_RESEARCH.md` §2 | Needs Founder review |
| P1-AC4 | Quy trình bán hàng được định nghĩa | `SALES_STRATEGY.md` | Needs Founder review |
| P1-AC5 | Backlog cải thiện `thietkevip.com` được ưu tiên từ audit thật | `THIETKEVIP_WEBSITE_AUDIT.md`, `thietkevip.com_site_mobile_2026-12-22.md` (13/13 trang + Mobile PSI) | **Verified (technical)**; chờ duyệt triển khai |
| P1-AC6 | Kiến trúc + 11 agent + backlog 90 ngày + risk register + security/API spec | `02_SYSTEM_ARCHITECTURE/*`, `BACKLOG_90_DAYS.md`, `RISK_REGISTER.md` | Implemented (chờ Founder review) |

## Phase 2 – Google Infrastructure & Initial Runtime (MP §19)
| ID | Tiêu chí | Bằng chứng | Status |
|---|---|---|---|
| P2-AC1 | Authorized service chỉ truy cập tài nguyên cần thiết (least privilege IAM) | 3 SA (`sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research`) trên `thietkevip` chỉ có `datastore.user`, `logging.logWriter` (+ `pubsub.publisher` cho orchestrator & sales-research); không Editor/Owner (`SECURITY_TESTS.md`) | **Verified** |
| P2-AC2 | Test service (A00 Orchestrator) deploy thành công | Local + Firestore backend: **Verified (11/11 pytest + live E2E)**; Cloud Run: chờ gắn Billing Account (`BLK-GCP-02`) | Blocked (Billing) |
| P2-AC3 | Firestore read/write tests pass | `projects/thietkevip/databases/(default)` (`asia-southeast1`, `freeTier: true`); `verify_gcp_live.py` pass R/W, idempotency, Approval Gate | **Verified** |
| P2-AC4 | Cloud Logging có log có cấu trúc | `verify_gcp_live.py` ghi + `gcloud logging read "logName:tkv-orchestrator"` đọc lại thành công (`2026-12-22T07:56:44Z`) | **Verified** |
| P2-AC5 | Secrets không lộ trong code/Git/logs | `.gitignore`, kiểm tra env không in secret (local **Verified**); Secret Manager chờ gắn Billing (`BLK-GCP-02`) | Partial / Blocked (Billing) |
| P2-AC6 | Cost alerts / budget controls cấu hình | Chờ Founder gắn Billing & tạo Budget Alert (`BLK-GCP-02`) | Blocked (Billing) |
| P2-AC7 | Google Workspace integration (Drive, Docs, Sheets, Gmail draft, Calendar) | `08_TESTING/WORKFLOW_TEST_CASES.md`, `07_GOOGLE_WORKSPACE/*` | **Verified** (5/5 dịch vụ pass) |

## Project-level
Xem `MASTER_PLAN.md` §25.
