# Cost Report – THIETKEVIP AI AGENCY

- Kỳ báo cáo: **Tuần 1 (Cập nhật 2026-12-23)**
- Trạng thái ngân sách: **Ưu tiên hạn mức Always Free (Founder phê duyệt `DEC-010`)**

## 1. Chi phí phát sinh thực tế đến 2026-12-23
| Hạng mục | Mức sử dụng thực tế | Chi phí ước tính | Ghi chú |
|---|---:|---:|---|
| Google Cloud Firestore (`thietkevip`, `asia-southeast1`) | <200 lượt đọc/ghi; <1 MB | **0₫** | `freeTier: true`, PITR tắt (Always Free: 50k đọc/ngày, 20k ghi/ngày, 1 GiB) |
| Google Cloud Pub/Sub (`thietkevip`) | 3 topics, <1 MB | **0₫** | Always Free: 10 GB/tháng |
| Google Cloud Secret Manager (`thietkevip`) | 2 phiên bản active (`psi-api-key` v1 + `gemini-api-key` v2) | **0₫** | Always Free: ≤6 active versions, ≤10k accesses/tháng |
| Google Cloud Run (`tkv-orchestrator`) | Deploy `v0.6.1` (`min-instances=0`, `max-instances=3`, `512Mi`) | **0₫** | Always Free: 2M req, 360k vCPU-s, 180k GiB-s/tháng |
| Firebase Hosting (`thietkevip`) | 1 preview channel (`d-d8976c90-d7b124`, ~9 KB HTML, tự xóa sau 30 ngày) | **0₫** | Always Free Spark/Blaze: 10 GB storage, 360 MB/ngày băng thông |
| Cloud Build & Artifact Registry | Các lần build Python 3.13-slim | **0₫** | Always Free: 2.500 build-phút/tháng; 0,5 GB Artifact Registry (cần dọn image cũ định kỳ) |
| PageSpeed Insights API | ~20 lượt đo thật (13 trang `thietkevip.com` + 3 DN pilot + E2E + GĐ1 Cũ/Mới) | **0₫** | Miễn phí trong hạn mức ngày |
| Gemini API (`gemini-3.5-flash-lite`) | Free Tier (`tkv-gemini-free-2026`, ADK test + GĐ1 demo `cokhitantai.com`) | **0₫** | Miễn phí trong hạn mức Free Tier (chỉ dùng cho dữ liệu công khai – `RISK-011`) |
| Google Workspace | Tài khoản hiện có (`vanhoai@gmail.com`) | **0₫** | Drive, Docs, Sheets, Gmail, Calendar |
| **Tổng cộng** | — | **0₫** | Nằm hoàn toàn trong hạn mức miễn phí |

## 2. Khuyến nghị kiểm soát chi phí
1. Thiết lập **Budget Alert** trên Billing Account (`01F438-E50047-83179D`) với các mốc cảnh báo sớm (ví dụ $1 / $5 / $10/tháng) để phát hiện sớm mọi phát sinh ngoài Always Free.
2. Dọn các image container cũ trong Artifact Registry (`cloud-run-source-deploy`) sau mỗi 3–5 lần deploy để luôn giữ dung lượng dưới 0,5 GB miễn phí.
3. Không bật Cloud Tasks / Firestore PITR cho tới khi có tải dự án thực sự cần.
