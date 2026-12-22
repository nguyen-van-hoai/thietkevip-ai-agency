# Google Cloud Architecture & Phase 2 Setup Plan (v0.1)

- Trạng thái: **Implemented (design & verified GCP inspection)** · Cập nhật: 2026-12-22
- Tài khoản xác thực: `vanhoai@gmail.com` (ADC đã cấu hình)
- Nguồn tài liệu đối chiếu (truy cập 2026-12-22):
  - Google ADK Python & Cloud Run: `https://google.github.io/adk-docs/` · `https://adk.dev/`
  - Gemini API & `google-genai` SDK: `https://ai.google.dev/gemini-api/docs` · `https://ai.google.dev/pricing`
  - Cloud Run / Firestore / Secret Manager / Pub/Sub / Cloud Tasks: `https://cloud.google.com/run/docs`, `https://cloud.google.com/firestore/docs`, `https://cloud.google.com/secret-manager/docs`, `https://cloud.google.com/pubsub/docs`, `https://cloud.google.com/tasks/docs`

## 1. Kết quả kiểm tra thực tế project `thietkevip` (2026-12-22)
- Project sẵn có: `thietkevip` (`ACTIVE`).
- API đang bật (8): `apikeys.googleapis.com`, `gmail.googleapis.com`, `maps-backend.googleapis.com`, `maps-embed-backend.googleapis.com`, `pagespeedonline.googleapis.com`, `people.googleapis.com`, `recaptchaenterprise.googleapis.com`, `telemetry.googleapis.com`.
- Service account tùy chỉnh: `0`. GCS bucket: `0`.
- API **chưa bật**: `firestore.googleapis.com`, `run.googleapis.com`, `secretmanager.googleapis.com`, `cloudtasks.googleapis.com`, `pubsub.googleapis.com`, `cloudscheduler.googleapis.com`, `artifactregistry.googleapis.com`, `cloudbuild.googleapis.com`, `logging.googleapis.com`.

## 2. Kiến trúc triển khai đề xuất (Region `asia-southeast1` – Singapore)
- **Region chuẩn:** `asia-southeast1` (gần Việt Nam nhất, hỗ trợ đủ Cloud Run, Firestore Native, GCS, Cloud Tasks, Pub/Sub).
- **Môi trường:** khuyến nghị tách project `thietkevip-dev` (thử nghiệm) và dùng `thietkevip` cho production, hoặc bắt đầu trên `thietkevip` với tiền tố dịch vụ `dev-*` nếu Founder muốn gọn một project trước (cần Founder chọn).
- **Thành phần MVP Phase 2:**
  1. **Cloud Run (`tkv-orchestrator`)**: dịch vụ Python 3.13 + Google ADK + FastAPI, `--no-allow-unauthenticated`, `--max-instances=3`, gắn `sa-tkv-orchestrator`.
  2. **Firestore Native (`(default)`, `standard`, `asia-southeast1`)**: 1 database miễn phí/project làm Source of Truth (50k đọc/ngày, 20k ghi/ngày, 1 GiB lưu trữ trong Always Free).
  3. **Secret Manager**: lưu `psi-api-key`, `gemini-api-key` (6 phiên bản active + 10.000 lượt đọc/tháng miễn phí).
  4. **Pub/Sub**: sự kiện nội bộ `lead.created`, `audit.completed`, `approval.decided` (10 GB/tháng miễn phí).
  5. **Cloud Tasks** (Phase 3): hàng đợi tác vụ có retry/rate-limit (không có Always Free; ~$0,40/1 triệu thao tác).
  6. **Cloud Storage (`tkv-audits-{project}`)**: lưu báo cáo/screenshot với lifecycle xoá sau 180 ngày.
  7. **Cloud Logging + Budget Alert**: log JSON có cấu trúc; bắt buộc cài Budget Alert (đề xuất mốc 50% / 80% / 100% ngân sách tháng Founder duyệt) trước khi chạy tải thật.
- **Lưu ý bảo mật dữ liệu Gemini API (nguồn `ai.google.dev`):**
  - Free Tier của Gemini Developer API cho phép Google dùng dữ liệu đầu vào để cải thiện sản phẩm → **chỉ dùng cho thử nghiệm nội bộ/dữ liệu công khai**, tuyệt đối không gửi dữ liệu bí mật khách hàng qua Free Tier.
  - Khi xử lý dữ liệu khách hàng thật (Phase 4+): dùng Paid Tier hoặc Vertex AI để đảm bảo dữ liệu không bị dùng huấn luyện.

## 3. Kế hoạch triển khai GCP Phase 2 (cần Founder phê duyệt trước khi chạy)

> Mọi cú pháp lệnh dưới đây đã được kiểm chứng trực tiếp qua `gcloud help <leaf_command>` ngày 2026-12-22. Các thao tác bật API, tạo/gắn IAM và cấu hình billing nằm trong nhóm yêu cầu xác nhận rõ ràng của Founder (không chạy tự động).

### Bước 1 – Xác thực cú pháp (`gcloud help`)
Đã chạy thành công cho 6 lệnh lá: `services enable`, `iam service-accounts create`, `projects add-iam-policy-binding`, `firestore databases create`, `secrets create`, `run deploy`.

### Bước 2 – Kiểm tra tham số & Dry-run
Không lệnh nào trong 6 lệnh trên hỗ trợ `--dry-run` / `--validate-only`. Mọi lệnh chạy với `--project=<PROJECT_ID>` tường minh, `--location=asia-southeast1` / `--region=asia-southeast1` và `--quiet`.

### Bước 3 – Nhóm lệnh cần Founder phê duyệt thực thi (thay `<PROJECT_ID>` bằng `thietkevip` hoặc `thietkevip-dev`)
1. **Bật APIs cốt lõi (Prohibited without approval):**
   ```text
   gcloud services enable firestore.googleapis.com run.googleapis.com secretmanager.googleapis.com pubsub.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com logging.googleapis.com --project=<PROJECT_ID> --quiet
   ```
   *(Chưa bật `cloudtasks.googleapis.com` ở ngày 1 để tránh phát sinh phí ngoài Always Free; bật ở Phase 3 khi cần hàng đợi.)*
2. **Tạo Firestore Native (Always Free 1 DB/project):**
   ```text
   gcloud firestore databases create --location=asia-southeast1 --type=firestore-native --edition=standard --project=<PROJECT_ID> --quiet
   ```
3. **Tạo 3 Service Accounts cốt lõi & gắn IAM tối thiểu (Prohibited without approval):**
   - `sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research` qua `gcloud iam service-accounts create ... --project=<PROJECT_ID> --quiet`.
   - Gắn `roles/datastore.user`, `roles/logging.logWriter`, `roles/pubsub.publisher` (theo `SECURITY_ARCHITECTURE.md`) qua `gcloud projects add-iam-policy-binding <PROJECT_ID> --member="serviceAccount:..." --role="..." --condition=None --quiet`.
4. **Tạo Secret Manager vỏ (không chứa giá trị trong lệnh):**
   - `gcloud secrets create psi-api-key --replication-policy=automatic --project=<PROJECT_ID> --quiet`
   - `gcloud secrets create gemini-api-key --replication-policy=automatic --project=<PROJECT_ID> --quiet`
5. **Cấu hình Billing & Budget Alert:**
   - Founder xác nhận tài khoản billing và mức trần ngân sách tháng trên Google Cloud Console (Billing → Budgets & alerts).
6. **Deploy thử `tkv-orchestrator` lên Cloud Run:**
   ```text
   gcloud run deploy tkv-orchestrator --source=services/orchestrator --region=asia-southeast1 --service-account=sa-tkv-orchestrator@<PROJECT_ID>.iam.gserviceaccount.com --no-allow-unauthenticated --max-instances=3 --project=<PROJECT_ID> --quiet
   ```
