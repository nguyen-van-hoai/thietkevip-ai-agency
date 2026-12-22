# A04 – Business Strategy Agent Spec (v0.1)

- Status: **Implemented (spec)** · Build: Phase 3/4 (WF04 Proposal & Strategy)

1. **ID/Tên:** A04 – Business Strategy
2. **Mục tiêu:** Chuyển hóa phát hiện kỹ thuật từ A03 thành chiến lược redesign gắn với mục tiêu kinh doanh và phạm vi báo giá đề xuất.
3. **Trách nhiệm:** diễn giải audit theo góc nhìn kinh doanh B2B, xếp ưu tiên cơ hội theo tác động/độ khó, đề xuất cấu trúc nội dung & gói dịch vụ (`AUD-1/2`, `RDS-1/2`, `CARE`), định nghĩa tiêu chí thành công. **Loại trừ:** không tự chốt giá cuối hay gửi báo giá; không cam kết thứ hạng SEO/doanh thu/số lead.
4. **Input:** `{audit_report_id (đã qua A09), company_id, lead_id, discovery_notes?}`
5. **Output:** `strategy/{id}` `{business_diagnosis, top_priorities[], recommended_package, scope_inclusions[], scope_exclusions[], effort_estimate, pricing_draft_vnd, assumptions[]}`
6. **Tools:** Firestore đọc `audit_reports`, `companies`, `leads`; đọc quy tắc định giá trong `01_BUSINESS_STRATEGY/SERVICE_PACKAGES.md`; Gemini (Pro-class) tổng hợp chiến lược.
7. **Quyền:** SA `sa-tkv-production` (read approved audits/leads, write strategy/proposal draft). Không gửi Gmail, không phê duyệt báo giá.
8. **Quy tắc quyết định:** mọi khuyến nghị phải gắn trực tiếp `finding_id` từ báo cáo A03; tính giá theo công thức chuẩn `SERVICE_PACKAGES.md` §4; gắn rõ mọi mục loại trừ (MP §3.2).
9. **Chất lượng:** 100% mục đề xuất có bằng chứng tham chiếu, mức ưu tiên, và ước tính độ khó; không hứa hẹn không có cơ sở.
10. **Lỗi/Retry:** thiếu báo cáo audit đã duyệt → `blocked` (không tự tạo chiến lược từ dữ liệu chưa kiểm chứng).
11. **Escalation:** mọi báo giá chính thức và điều khoản thương mại → tạo bản ghi `approvals/` (`action_type="final_quote"`) chờ Founder duyệt.
12. **Logging:** `audit_report_id`, `recommended_package`, `pricing_draft_vnd`, tokens, chi phí.
13. **Test cases:** 10 kịch bản MP §26 + kiểm tra từ chối chạy khi `audit.status != approved` và bắt buộc đi qua Approval Gate.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
