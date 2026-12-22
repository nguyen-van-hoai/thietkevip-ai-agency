# WF08 – WordPress Development Specification (v0.1)

- Trạng thái: **Implemented (spec)** · Owner: **A07 Web Development** · Cập nhật: 2026-12-22
- Trigger: `project.design_frozen == true` (từ WF07).
- Idempotency key: `wf08:{project_id}:build-{version}`.

## Luồng xử lý (theo `06_WEBSITE_PRODUCTION/WORDPRESS_STANDARD.md`)
1. Khảo sát môi trường kỹ thuật hiện hữu (hosting/PHP/WP version/theme/plugins) và sao lưu trước khi thao tác.
2. Triển khai hoàn toàn trên **môi trường Staging** (cấm sửa trực tiếp Production).
3. Dựng theme/template chuẩn responsive (375/768/1280px), cài biểu mẫu + SMTP, tối ưu ảnh WebP/preload hero LCP, gắn bảng **301 Redirect** giữ URL cũ và JSON-LD.
4. Lập tài liệu bàn giao kỹ thuật (danh sách plugin, cấu hình, thông số cache, tài khoản quản trị).
5. Chuyển bản dựng sang trạng thái `staging_ready` kích hoạt **WF09 (A09 QA)**; mọi lệnh deploy Production bị khóa cứng bởi **Approval Gate (`prod_deploy`)**.

## Xử lý lỗi
- Xung đột plugin hoặc lỗi PHP trên staging → khôi phục snapshot staging, ghi log lỗi và báo A00.
