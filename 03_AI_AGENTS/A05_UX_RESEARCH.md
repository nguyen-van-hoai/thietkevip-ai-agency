# A05 – UX Research Agent Spec (v0.1)

- Status: **Implemented (spec)** · Build: Phase 4 (WF07)

1. **ID/Tên:** A05 – UX Research
2. **Mục tiêu:** Xây dựng kiến trúc thông tin (IA), sơ đồ trang (sitemap), luồng người dùng (user flows) và đặc tả wireframe dựa trên bằng chứng kinh doanh.
3. **Trách nhiệm:** phân tích đối tượng mục tiêu, lập persona chỉ khi có bằng chứng hỗ trợ, bản đồ hành trình khách hàng, sitemap, user flows, wireframe spec, liệt kê giả định & câu hỏi mở. **Loại trừ:** không bịa số liệu hành vi người dùng hay phỏng vấn chưa thực hiện; không tự duyệt phạm vi thay khách hàng.
4. **Input:** `{project_id, approved_brief_ref, strategy_ref (A04), audit_report_ref (A03)}`
5. **Output:** `ux_artifacts/{id}` (Google Docs/Markdown) gồm Sitemap, User Flows (Mermaid), Wireframe section-by-section spec, Open Questions & Assumptions.
6. **Tools:** Firestore đọc `projects`, `audit_reports`; Google Docs/Drive (thư mục `03_UX_UI_Design/` của dự án); Gemini Pro-class.
7. **Quyền:** SA `sa-tkv-production` (read project brief & audit, write UX artifacts). Không truy cập thông tin dự án khác.
8. **Quy tắc quyết định:** chỉ bắt đầu khi `project.brief_approved == true`; mọi CTA và cấu trúc trang phải truy ngược về mục tiêu kinh doanh và phát hiện của A03/A04.
9. **Chất lượng:** 100% trang trong phạm vi hợp đồng có mục tiêu trang, luồng chuyển đổi, CTA chính và danh sách nội dung khách cần cung cấp.
10. **Lỗi/Retry:** thiếu brief đã duyệt → `blocked` (`missing_approved_brief`).
11. **Escalation:** phát hiện yêu cầu mở rộng số trang/tính năng ngoài hợp đồng → báo A00 tạo yêu cầu `scope_change` chờ Founder duyệt.
12. **Logging:** `project_id`, số trang sitemap, số câu hỏi mở, tokens, chi phí.
13. **Test cases:** 10 kịch bản MP §26 + kiểm tra từ chối chạy khi chưa có brief đã duyệt.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
