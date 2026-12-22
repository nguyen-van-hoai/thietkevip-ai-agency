# Deployment Guide – THIETKEVIP AI Agency (v0.1)

- Trạng thái: **Ready for Cloud Run (đang chờ gắn Billing Account `BLK-GCP-02`)** · Cập nhật: 2026-12-22
- Target Project: `thietkevip` (`493249363486`) · Region: `asia-southeast1` (Singapore)

## 1. Kiến trúc triển khai
- **Runtime:** Google Cloud Run (`tkv-orchestrator`) chạy container từ `services/orchestrator/Dockerfile` (Python 3.13-slim + FastAPI + Google ADK `2.17.1` + `FirestoreStore`).
- **Database:** Firestore Native (`(default)`, `standard`, `asia-southeast1`, `freeTier: true`) — đã tạo và kiểm chứng sống.
- **Bảo mật:**
  - Gắn Service Account tối thiểu quyền `sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com`.
  - Bắt buộc `--no-allow-unauthenticated` (chỉ Founder hoặc Cloud Scheduler/Pub/Sub có quyền `roles/run.invoker` mới gọi được).
  - Bắt buộc `--min-instances=0 --max-instances=3` để giữ trong hạn mức Always Free.
  - Inject API keys từ Secret Manager (`--set-secrets=PSI_API_KEY=psi-api-key:latest,GEMINI_API_KEY=gemini-api-key:latest`), tuyệt đối không truyền key dạng plain env var.

## 2. Quy trình hoàn tất triển khai sau khi Founder gắn Billing + Budget Alert
1. Bật 4 API còn lại:
   `gcloud services enable run.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com --project=thietkevip --quiet`
2. Tạo Secret Manager & nạp phiên bản bí mật (đọc từ file tạm rồi xóa ngay, không in log):
   `gcloud secrets create psi-api-key --replication-policy=automatic --project=thietkevip --quiet`
   `gcloud secrets add-iam-policy-binding psi-api-key --member="serviceAccount:sa-tkv-audit@thietkevip.iam.gserviceaccount.com" --role="roles/secretmanager.secretAccessor" --condition=None --project=thietkevip --quiet`
3. Deploy Cloud Run:
   `gcloud run deploy tkv-orchestrator --source=services/orchestrator --region=asia-southeast1 --service-account=sa-tkv-orchestrator@thietkevip.iam.gserviceaccount.com --no-allow-unauthenticated --min-instances=0 --max-instances=3 --memory=512Mi --set-env-vars=TKV_STORE_BACKEND=firestore,GOOGLE_CLOUD_PROJECT=thietkevip --project=thietkevip --quiet`
4. Kiểm thử sau deploy:
   - Lấy URL bằng `gcloud run services describe tkv-orchestrator --region=asia-southeast1 --project=thietkevip --format="value(status.url)" --quiet`.
   - Gọi `/health` kèm ID token của Founder (`Authorization: Bearer <token>`) → kiểm tra `"storage_backend": "firestore"`.
   - Kiểm tra Cloud Logging bằng `gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=tkv-orchestrator" --project=thietkevip --limit=10 --quiet`.

## 3. Mở giao diện web Founder Control Center an toàn (IAM Proxy)
Dịch vụ Cloud Run luôn chạy ở chế độ riêng tư (`--no-allow-unauthenticated`). Để mở giao diện quản trị & nút duyệt `Approval_Inbox` trên trình duyệt mà không mở công khai ra Internet:

```powershell
# Cách 1: Chạy trực tiếp 1 lệnh
gcloud.cmd run services proxy tkv-orchestrator --region=asia-southeast1 --project=thietkevip --port=8080
# Sau đó mở: http://127.0.0.1:8080

# Cách 2: Chạy script có sẵn
powershell -ExecutionPolicy Bypass -File services\orchestrator\scripts\open_control_center.ps1
```
