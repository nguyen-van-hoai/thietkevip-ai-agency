# WF09 – QA & Delivery Specification (v0.1)

- Trạng thái: **Implemented (spec)** · Owner: **A09 QA & Testing** · Cập nhật: 2026-12-22
- Trigger: `staging_ready` (từ WF08).
- Idempotency key: `wf09:{project_id}:build-{version}`.

## Luồng xử lý (theo `06_WEBSITE_PRODUCTION/QA_CHECKLIST.md`)
1. Kiểm thử độc lập toàn bộ luồng chính trên staging: điều hướng, link 404, form/SMTP, responsive 3 breakpoint, trình duyệt, accessibility cơ bản, SEO/301 Redirect/indexing, hiệu năng thật qua A03 + PSI, bảo mật cơ bản và sẵn sàng backup/restore.
2. Ghi nhận danh sách lỗi (`defects[]`) kèm mức độ nghiêm trọng, bước tái lập và bằng chứng.
3. Nếu còn lỗi `Critical`/`High`: trả `release_recommendation = fail` về A07 khắc phục và kiểm thử lại độc lập.
4. Khi đạt `Pass`: tạo yêu cầu **Approval Gate (`prod_deploy`)** trình Founder duyệt phát hành lên Production; sau go-live chạy kiểm tra xác nhận cuối cùng và lưu bộ tài liệu bàn giao vào `05_QA_and_Handover/`.

## Xử lý lỗi
- Staging không phản hồi → retry 2 lần cách 60 giây, sau đó chuyển `blocked` báo A00 & Founder.
