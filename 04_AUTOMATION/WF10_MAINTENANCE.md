# WF10 – Maintenance & Reporting Specification (v0.1)

- Trạng thái: **Implemented (spec)** · Owner: **A10 Operations + A09 QA** · Cập nhật: 2026-12-22
- Trigger: Lịch định kỳ Cloud Scheduler (tuần/tháng theo gói Care).
- Idempotency key: `wf10:{project_id}:{period}`.

## Luồng xử lý
1. Kiểm tra tự động trên các website thuộc gói Care: HTTP status/uptime, hạn chứng chỉ SSL, kiểm tra hoạt động form chính, rà soát bản sao lưu gần nhất, kiểm tra bản cập nhật bảo mật WordPress/plugin và theo dõi hạn gia hạn tên miền/hosting (khi được ghi nhận).
2. Lưu kết quả vào Firestore `maintenance_checks/`.
3. Sinh báo cáo bảo trì định kỳ cho khách hàng và tạo **bản nháp Gmail** (Founder duyệt trước khi gửi).
4. **Quy tắc an toàn:** tuyệt đối không tự động cập nhật core/theme/plugin rủi ro thẳng lên Production; mọi bản cập nhật lớn phải chạy thử trên Staging trước.

## Xử lý lỗi & Escalation
- Website trả HTTP 5xx, hết hạn SSL (<14 ngày) hoặc form lỗi → tạo sự kiện `severity=CRITICAL` và cảnh báo ngay cho Founder.
