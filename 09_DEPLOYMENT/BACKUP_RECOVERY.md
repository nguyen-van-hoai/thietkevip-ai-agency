# Backup & Recovery Strategy (v0.1)

- Trạng thái: **Implemented (policy & runbook)** · Diễn tập khôi phục: dự kiến Phase 6 (`B-601`, MP §23)
- Cập nhật: 2026-12-22

## 1. Dữ liệu cần sao lưu
| Nguồn | Chính sách sao lưu | Mục tiêu RPO / RTO | Chi phí |
|---|---|---|---|
| Git repository (`THIETKEVIP-AI-AGENCY`) | Version control Git + khuyến nghị push remote private (GitHub/Cloud Source) | RPO: mỗi commit · RTO: <5 phút | 0₫ |
| Firestore Native (`thietkevip`) | Giai đoạn MVP Always Free: snapshot export định kỳ thủ công/script hoặc JSON dump về thư mục bảo mật; giai đoạn vận hành thật: bật Firestore scheduled export sang GCS `tkv-backups` (`asia-southeast1`) khi Founder duyệt | RPO: 24h · RTO: <1 giờ | PITR tắt ở MVP để giữ Always Free (`DEC-010`) |
| Google Drive / Docs / Sheets | Lịch sử phiên bản gốc của Google Workspace (Revision History) | Tự động | 0₫ |
| WordPress khách hàng (Phase 4–5) | Backup đầy đủ DB + `wp-content` trước mọi bản cập nhật; lưu ngoài máy chủ web | RPO: theo gói Care (tuần/ngày) | Theo hạ tầng khách |
| Secret Manager | Không sao lưu giá trị dạng văn bản thuần; giữ quy trình tạo lại API key mới (rotation) khi mất | RTO: <15 phút | Always Free (≤6 versions) |

## 2. Quy trình khôi phục (Runbook)
1. **Lỗi dịch vụ Cloud Run (`tkv-orchestrator`):** rollback ngay về revision ổn định trước đó trên Cloud Run (`gcloud run services update-traffic`) hoặc redeploy từ Git commit ổn định.
2. **Mất/lỗi dữ liệu Firestore:** phục hồi từ bản export gần nhất (`gcloud firestore import`) trên database staging trước khi khôi phục production (yêu cầu Founder duyệt).
3. **Lộ API key:** thu hồi key ngay trên Google AI Studio / GCP Console, tạo key mới, nạp version mới vào Secret Manager và vô hiệu hóa version cũ.
