# Monitoring, Logging & Cost Controls (v0.1)

- Trạng thái: **Implemented (Cloud Logging verified; Budget Alert chờ gắn Billing `BLK-GCP-02`)** · Cập nhật: 2026-12-22

## 1. Structured Cloud Logging (`thietkevip`)
- Log name: `projects/thietkevip/logs/tkv-orchestrator` (đã xác minh ghi & đọc qua `gcloud logging read` ngày 2026-12-22).
- Mọi sự kiện quan trọng phải có: `timestamp`, `type`, `severity`, `actor`, `target_ref`, `details` (tuyệt đối không ghi secret hay PII).
- Sự kiện bảo mật cần cảnh báo ngay (`severity >= HIGH`):
  - `security.approval_bypass_blocked`
  - `security.unauthorized_approval_attempt`
  - `approval.requested`

## 2. Giới hạn bảo vệ hạn mức Always Free (MP §27)
| Dịch vụ | Hạn mức Always Free | Kiểm soát cài đặt |
|---|---|---|
| Firestore Native | 50k đọc/ngày, 20k ghi/ngày, 1 GiB | `freeTier: true`, PITR tắt, query có `.limit()` |
| Cloud Run | 2M req/tháng, 360k vCPU-s, 180k GiB-s | `--min-instances=0`, `--max-instances=3`, `--memory=512Mi` |
| Pub/Sub | 10 GB/tháng | Chỉ 3 topic sự kiện cốt lõi |
| Secret Manager | 6 active versions, 10k accesses/tháng | Tối đa 2–3 secret ở MVP, cache trong tiến trình |
| PageSpeed Insights API | Miễn phí có hạn mức ngày | Dedup `wf03:{url}:{strategy}:{date}` tránh đo trùng trong ngày |
| Gemini API | Theo token (chú ý quyền riêng tư Free Tier) | Chọn model Flash cho tác vụ thường, Pro cho chiến lược; cache nghiên cứu 30 ngày (`RISK-011`) |

## 3. Lịch kiểm tra định kỳ
- Hằng ngày: rà soát `Approval_Inbox`, task `failed`/`blocked`, log `severity>=ERROR`.
- Hằng tuần: lập `10_REPORTS/COST_REPORT.md` và `KPI_REPORT.md` từ dữ liệu thật.
