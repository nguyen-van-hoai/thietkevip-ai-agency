# Data Governance & Privacy Policy (v0.1)

- Trạng thái: **Implemented (policy)** · Cập nhật: 2026-12-22
- Tham chiếu: MP §8, §15; Nghị định 13/2023/NĐ-CP (Bảo vệ dữ liệu cá nhân); Nghị định 91/2020/NĐ-CP (Chống tin nhắn/email rác).

## 1. Phân loại dữ liệu
| Mức | Ví dụ | Nơi lưu | Mã hóa / Truy cập |
|---|---|---|---|
| Public | Nội dung website công khai, tài liệu nghiên cứu ngành | Repo / GCS / Firestore | Đọc nội bộ |
| Internal Business | Lead scoring, audit nháp, log vận hành, KPI | Firestore / Cloud Logging | Chỉ SA được cấp quyền + Founder |
| Confidential (Customer) | Hợp đồng, báo giá, tài liệu nội bộ khách hàng, bản sao lưu WP | Drive thư mục riêng theo `customer_id`, GCS private | Cô lập theo dự án, không tái sử dụng giữa khách hàng |
| Restricted (Secrets) | API keys, mật khẩu staging, OAuth tokens | **Chỉ Secret Manager** | Cấm lưu Git, prompt, log, Firestore |

## 2. Tối thiểu hóa dữ liệu (Data Minimization)
- Lead sourcing (WF01) chỉ thu thập thông tin pháp nhân công khai: tên doanh nghiệp, website, ngành nghề, địa chỉ trụ sở, email/điện thoại công ty công bố trên web.
- Không scrape tài khoản mạng xã hội cá nhân hoặc lưu số di động cá nhân nếu chủ thể chưa cung cấp trực tiếp.
- Mỗi bản ghi `companies` và `contacts` bắt buộc có `source_url`, `collected_at`, `is_personal`, `legal_basis`.

## 3. Lưu trữ & Xoá dữ liệu (Retention & Deletion)
- Theo bảng Retention trong `05_DATA_AND_CRM/DATABASE_SCHEMA.md`:
  - `agent_runs` và screenshot GCS: tự động xoá sau **180 ngày** (GCS Lifecycle Rule).
  - `contacts` có yếu tố cá nhân không tương tác: xoá sau **12 tháng**.
  - `leads` không chuyển đổi: ẩn danh/xoá sau **24 tháng**.
  - `approvals` & tài chính (`expenses`, hợp đồng): giữ 5–10 năm theo quy định kế toán.
- Mọi thao tác xoá hoặc xuất dữ liệu khách hàng theo yêu cầu (DSAR) bắt buộc đi qua `approvals/` với xác nhận của Founder.

## 4. Sao lưu & Khôi phục
- Firestore scheduled export sang GCS bucket riêng (`tkv-backups`, region `asia-southeast1`) khi kích hoạt Phase 2/5 (lưu ý: tính năng backup/export không nằm trong free tier → cần Founder duyệt trước khi bật).
- Diễn tập restore tối thiểu 1 lần trước MVP (Phase 6, MP §23).
