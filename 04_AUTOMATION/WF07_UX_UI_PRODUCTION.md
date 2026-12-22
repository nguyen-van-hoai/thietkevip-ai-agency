# WF07 – UX/UI Production Specification (v0.1)

- Trạng thái: **Implemented (spec)** · Owner: **A04, A05, A06 (A09 rà soát)** · Cập nhật: 2026-12-22
- Trigger: `project.brief_approved == true`.
- Idempotency key: `wf07:{project_id}:{stage}:v{version}`.

## Luồng xử lý (theo `06_WEBSITE_PRODUCTION/UX_PROCESS.md` & `UI_PROCESS.md`)
1. Đọc Brief đã duyệt + Audit (A03) + Chiến lược (A04). Chặn (`blocked`) nếu thiếu Brief đã duyệt.
2. A05 tạo Sitemap, User Flows (Mermaid), đặc tả Wireframe và danh sách câu hỏi mở vào `03_UX_UI_Design/`.
3. A06 tạo định hướng thị giác, Design Tokens, đặc tả UI Desktop/Mobile (và Figma nếu được cấp quyền).
4. A09 kiểm tra nhất quán UX/UI, độ tương phản WCAG AA và độ nhẹ phần tử trên fold (LCP).
5. Trình khách hàng duyệt (tối đa 2 vòng sửa theo gói) và ghi bản ghi phê duyệt **`design_frozen = true`** trước khi kích hoạt WF08.

## Xử lý lỗi
- Khách chưa cung cấp bộ nhận diện/nội dung → đặt task `blocked` (`waiting_client_assets`), A10 tạo nháp nhắc lịch gửi Founder duyệt.
