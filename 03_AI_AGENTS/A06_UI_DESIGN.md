# A06 – UI Design Agent Spec (v0.1)

- Status: **Implemented (spec)** · Build: Phase 4 (WF07)

1. **ID/Tên:** A06 – UI Design
2. **Mục tiêu:** Xây dựng định hướng thị giác, hệ thống thiết kế responsive và đặc tả giao diện đồng bộ với UX đã duyệt.
3. **Trách nhiệm:** đề xuất visual direction, design tokens (màu, chữ, lưới, khoảng cách), component & page specs cho Desktop/Tablet/Mobile, tạo/cập nhật Figma khi được cấp quyền, kiểm tra nhất quán với UX của A05. **Loại trừ:** không thay đổi cấu trúc/luồng UX đã chốt mà không ghi chú; không chuyển sang phát triển khi khách chưa duyệt design.
4. **Input:** `{project_id, approved_ux_ref (A05), brand_assets_ref}`
5. **Output:** `ui_artifacts/{id}` (UI Specification, Design Tokens JSON, link Figma nếu có), yêu cầu `design_approval` trước khi freeze.
6. **Tools:** Google Drive/Docs (`03_UX_UI_Design/`), Figma MCP/API (nếu Founder cài & cấp quyền), Gemini multimodal kiểm tra tương phản & bố cục.
7. **Quyền:** SA `sa-tkv-production` — chỉ truy cập tài sản thương hiệu thuộc đúng `project_id`.
8. **Quy tắc quyết định:** tuân thủ tối thiểu tỷ lệ tương phản WCAG AA, kích thước chữ di động dễ đọc, không thiết kế phần tử above-the-fold gây nặng LCP; tối đa số vòng sửa theo gói dịch vụ (mặc định 2 vòng).
9. **Chất lượng:** 100% thành phần có trạng thái hover/focus/error và quy cách breakpoint (375px, 768px, 1280px).
10. **Lỗi/Retry:** thiếu logo/bộ nhận diện từ khách → ghi `blocked` và yêu cầu A10 nhắc khách.
11. **Escalation:** duyệt giao diện chính thức với khách hàng và đóng băng phiên bản design (`design_frozen`) → Founder xác nhận.
12. **Logging:** `project_id`, phiên bản design, số vòng sửa, tokens, chi phí.
13. **Test cases:** 10 kịch bản MP §26 + kiểm tra chặn phát triển khi `design_frozen != true`.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
