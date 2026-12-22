# WF01 – Lead Generation Workflow Specification (v0.1)

- Trạng thái: **Implemented & Verified (local + live Firestore + Sheets sync)** · Cập nhật: 2026-12-22
- Owner Agent: **A02 Lead Generation** (phối hợp A01 Business Research, A03 Website Audit)
- Mã nguồn: `services/orchestrator/app/lead_service.py` · Endpoint: `POST /leads`, `POST /workflows/wf01/discover`

## 1. Luồng xử lý
1. Nhận doanh nghiệp nguồn công khai thuộc ngách ưu tiên (`xay_dung`, `dien_mat_troi`, `san_xuat_b2b`).
2. Chuẩn hóa tên miền (`normalize_domain`: bỏ `www.`, chữ thường, IDNA, chặn IP/localhost).
3. Kiểm tra trùng lặp bằng khóa tất định `company_id = sha256(domain)[:20]`, `lead_id = lead_{company_id}`. Nếu đã tồn tại: hợp nhất `source_urls[]`, tăng `version`, **không tạo bản ghi trùng**.
4. Kiểm lọc liên hệ theo **Nghị định 13/2023/NĐ-CP**: chấp nhận email theo domain công ty, email bộ phận (`info@`, `sales@`, `lienhe@`…), điện thoại DN, Zalo OA; **loại bỏ** email cá nhân (`@gmail.com` tên riêng) trừ khi được công bố công khai là kênh giao dịch chính thức.
5. Bắt buộc ghi `source_url` và `collected_at` (thiếu `source_url` → từ chối `422`).
6. Lưu `companies/*`, `contacts/*`, `leads/*` vào Firestore Native (`thietkevip`), phát sự kiện `lead.created`.
7. Kích hoạt WF02 chấm điểm và đồng bộ lên `THIETKEVIP_CRM_Dashboard` (`Leads_CRM`).

## 2. Xử lý lỗi & Retry
- Domain không hợp lệ / SSRF / localhost → `400 Bad Request` (không retry).
- Lỗi mạng/audit trang đích → `502`, vẫn bảo toàn bản ghi company/lead để retry an toàn (idempotent).
- **Cổng phê duyệt (MP §9):** WF01 tuyệt đối không gửi email/Zalo tới prospect. Mọi outreach cần Founder duyệt riêng.
