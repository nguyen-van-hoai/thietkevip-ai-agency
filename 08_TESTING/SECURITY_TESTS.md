# Security Tests & IAM Verification Record (2026-12-22)

## 1. IAM Least-Privilege Audit – GCP Project `thietkevip` (`493249363486`)

Xác minh trực tiếp từ kết quả IAM policy của project `thietkevip` sau khi cấu hình:

| Service Account | Roles được cấp | Kiểm tra không có Editor/Owner | Trạng thái |
|---|---|---|---|
| `sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com` | `roles/datastore.user`, `roles/logging.logWriter`, `roles/pubsub.publisher` | Pass (không có `roles/editor`, `roles/owner`, `roles/iam.*`) | **Verified** |
| `sa-tkv-audit@thietkevip.iam.gserviceaccount.com` | `roles/datastore.user`, `roles/logging.logWriter` | Pass (không có Pub/Sub, không Editor/Owner) | **Verified** |
| `sa-tkv-sales-research@thietkevip.iam.gserviceaccount.com` | `roles/datastore.user`, `roles/logging.logWriter`, `roles/pubsub.publisher` | Pass (không Editor/Owner) | **Verified** |

## 2. Application Security & Approval Gate Tests (`services/orchestrator`)

| ID | Kiểm thử bảo mật | Kết quả | Trạng thái |
|---|---|---|---|
| SEC-01 | Chặn agent tự duyệt Approval Gate (`A07` gọi `POST /approvals/{id}/decide` → `403`) | Pass (cả local `pytest` và live Firestore `verify_gcp_live.py`) | **Verified** |
| SEC-02 | Chặn vượt rào chuyển trạng thái task đang `blocked` vì Approval (`403`) | Pass (`pytest::test_07`) | **Verified** |
| SEC-03 | Tính bất biến của bản ghi `approvals` sau khi Founder quyết định (`409`) | Pass (`pytest::test_07`) | **Verified** |
| SEC-04 | Chặn SSRF (`127.0.0.1`, `169.254.169.254`, `localhost`, `file://`, `javascript:`) & control chars | Pass (`pytest::test_10`) | **Verified** |
| SEC-05 | Không lưu secret trong Git / log (`PSI_API_KEY` đọc từ env; `.gitignore` chặn `.env`, `*.key`, `*credentials*.json`) | Pass | **Verified** |
| SEC-06 | Secret Manager per-secret `secretAccessor` (`psi-api-key`) & Cloud Run `--no-allow-unauthenticated` (`403` khi không có token) | Pass (`verify_cloud_run_live.py` trả `unauth_status_code: 403`, SA chạy bằng `sa-tkv-orchestrator`) | **Verified** |
