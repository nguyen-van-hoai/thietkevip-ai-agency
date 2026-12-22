# Security Architecture & IAM Matrix (v0.1)

- Trạng thái: **Implemented (design)** · Cập nhật: 2026-12-22
- Phạm vi: Least-privilege IAM trên Google Cloud, Secret Manager, Firestore, Workspace OAuth và tuân thủ pháp lý Việt Nam (MP §8, §9).

## 1. Nguyên tắc bắt buộc
1. **Least privilege:** mỗi nhóm agent dùng service account riêng, không dùng chung quyền Editor/Owner.
2. **Không key dài hạn dạng file JSON:** trên Cloud Run dùng Workload Identity gắn trực tiếp vào service account; phát triển local dùng ADC hoặc Service Account Impersonation.
3. **Bí mật chỉ nằm trong Secret Manager:** tuyệt đối không đưa API key, token, mật khẩu vào prompt, mã nguồn, Git, log hoặc tài liệu.
4. **Phân tách môi trường:** `dev` (chạy thử), `staging` (WordPress & pre-prod), `prod` (khách hàng). Agent A07 bị cấm triển khai production.
5. **Approval Gate cứng (MP §9):** hành động nhạy cảm bắt buộc có bản ghi `approvals/{id}` với `status=approved` và `decided_by=founder`.

## 2. Ma trận IAM Service Accounts (Phase 2–5)

| Service Account | Agent | GCP IAM Roles tối thiểu | Tài nguyên truy cập | Bị cấm tuyệt đối |
|---|---|---|---|---|
| `sa-tkv-orchestrator` | A00 | `roles/datastore.user`, `roles/cloudtasks.enqueuer`, `roles/pubsub.publisher`, `roles/logging.logWriter`, `roles/secretmanager.secretAccessor` (chỉ `gemini-api-key`) | Firestore (tasks, workflow_runs, approvals, agents, system_events), Cloud Tasks, Pub/Sub | Gửi email khách, sửa IAM, tự duyệt approval |
| `sa-tkv-sales-research` | A01, A02 | `roles/datastore.user` (ứng dụng giới hạn collections), `roles/pubsub.publisher`, `roles/logging.logWriter`, `roles/secretmanager.secretAccessor` (`gemini-api-key`) | Web công khai, Firestore (research, companies, contacts, leads) | Đọc customers/proposals/expenses, gửi outreach |
| `sa-tkv-audit` | A03 | `roles/datastore.user`, `roles/storage.objectCreator` (bucket `tkv-audits`), `roles/logging.logWriter`, `roles/secretmanager.secretAccessor` (`psi-api-key`, `gemini-api-key`) | HTTP GET công khai (tôn trọng robots.txt), PSI API, GCS audits | Đăng nhập WP, quét lỗ hổng, gửi báo cáo ra ngoài |
| `sa-tkv-production` | A04–A07 | `roles/datastore.user`, `roles/storage.objectAdmin` (bucket `tkv-artifacts`), `roles/logging.logWriter`, `roles/secretmanager.secretAccessor` (`wp-staging-*`, `gemini-api-key`) | Repo, Figma (nếu cấp), WordPress **staging** | WordPress **production**, thanh toán, ký HĐ |
| `sa-tkv-qa` | A09 | `roles/datastore.user`, `roles/storage.objectCreator` (bucket `tkv-qa`), `roles/logging.logWriter` | Môi trường test/staging (read-only code) | Sửa code/nội dung staging trực tiếp |
| `sa-tkv-ops` | A08, A10 | `roles/datastore.user`, `roles/logging.logWriter`, `roles/secretmanager.secretAccessor` (`workspace-oauth-*`) | Projects, Drive thư mục dự án, Calendar, Gmail **draft** | Gửi Gmail/xóa dữ liệu khách khi chưa có `approval_id` hợp lệ |

> **Lưu ý Phase 2 MVP:** Giai đoạn đầu (B-203) tạo trước 3 service account cốt lõi (`sa-tkv-orchestrator`, `sa-tkv-audit`, `sa-tkv-sales-research`) với quyền gắn ở cấp resource/secret thay vì project-wide khi GCP hỗ trợ (ví dụ gắn `roles/secretmanager.secretAccessor` trực tiếp lên từng secret).

## 3. Secret Manager Inventory (chỉ lưu tên secret, không bao giờ lưu giá trị)

| Secret Name | Dùng bởi | Chính sách xoay vòng |
|---|---|---|
| `psi-api-key` | `sa-tkv-audit` | 180 ngày |
| `gemini-api-key` | `sa-tkv-orchestrator`, `sa-tkv-sales-research`, `sa-tkv-audit` | 90 ngày |
| `wp-staging-creds` | `sa-tkv-production` (Phase 4) | 90 ngày / theo dự án |

## 4. Google Workspace OAuth Scopes (tối thiểu)
- Hiện đã kết nối tài khoản Founder (`vanhoai@gmail.com`) qua Workspace plugins (`gcalendar`, `gdocs`, `gdrive`, `gmail`, `gsheets`).
- Khi tích hợp tự động trên Cloud Run: ưu tiên Gmail scope `gmail.compose` (chỉ tạo nháp) thay vì `gmail.send` cho agent; gửi thật chỉ qua bước Founder duyệt.

## 5. Bảo vệ dữ liệu & Tuân thủ pháp lý Việt Nam
- **Nghị định 13/2023/NĐ-CP (Bảo vệ dữ liệu cá nhân):**
  - WF01/A02 chỉ thu thập thông tin doanh nghiệp công khai (tên pháp lý, domain, email/hotline công ty).
  - Không thu thập số điện thoại/email cá nhân khi không có cơ sở pháp lý; gắn cờ `is_personal=false` và ghi `source_url`, `collected_at`.
  - Hỗ trợ yêu cầu xoá/rút lại sự đồng ý (cần Founder duyệt theo MP §9).
- **Nghị định 91/2020/NĐ-CP (Chống tin nhắn rác, thư điện tử rác):**
  - Không gửi email/Zalo hàng loạt tự động; mọi đợt outreach cần Founder duyệt, giới hạn tần suất và có hướng dẫn từ chối nhận tin (opt-out).
- **Quyền truy cập khách hàng:** tài sản, credential và dữ liệu của khách hàng A không bao giờ được dùng làm ví dụ hay prompt cho khách hàng B.

## 6. Ghi log sự kiện bảo mật
Mọi thay đổi trạng thái `approvals/`, truy cập thất bại (401/403), thay đổi cấu hình nhạy cảm được ghi vào `system_events` (lưu 3 năm) và Cloud Logging (JSON có cấu trúc, không ghi PII/secret).
