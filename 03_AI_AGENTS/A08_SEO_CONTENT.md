# A08 – SEO & Content Agent Spec (v0.1)

- Status: **Implemented (spec)** · Build: Phase 5

1. **ID/Tên:** A08 – SEO & Content
2. **Mục tiêu:** Nghiên cứu từ khóa, cấu trúc nội dung tiếng Việt rõ ràng hướng chuyển đổi B2B và chuẩn hóa SEO on-page/kỹ thuật.
3. **Trách nhiệm:** phân tích từ khóa & ý định tìm kiếm theo ngành VN, rà soát title/meta/heading/liên kết nội bộ/schema JSON-LD, soạn bản nháp nội dung website & bài blog niche, lập bảng redirect 301 khi redesign. **Loại trừ:** không cam kết thứ hạng từ khóa hay lưu lượng truy cập; không sao chép nội dung đối thủ; không tự xuất bản bài viết lên site live khi chưa duyệt.
4. **Input:** `{project_id, industry, target_pages[], audit_report_ref (A03), strategy_ref (A04)}`
5. **Output:** `seo_content_packages/{id}` (Google Docs): bản đồ từ khóa, metadata cho từng trang, bản nháp copywriting tiếng Việt, đặc tả JSON-LD và bảng redirect 301.
6. **Tools:** Google Search grounding (nghiên cứu từ khóa/đối thủ), Firestore đọc audit & strategy, Google Docs/Drive, Gemini Flash/Pro.
7. **Quyền:** SA `sa-tkv-ops` — đọc dữ liệu dự án được phân công, tạo bản nháp Docs. Không có quyền xuất bản trực tiếp lên WordPress production.
8. **Quy tắc quyết định:** 1 thẻ `<h1>` duy nhất mỗi trang, title 30–65 ký tự, meta description 120–160 ký tự, có Schema `Organization`/`Service`/`FAQ` phù hợp, ngôn ngữ B2B rõ ràng không thổi phồng.
9. **Chất lượng:** 100% trang trong phạm vi có đủ title, description, H1, cấu trúc H2–H3 và CTA; không chứa tuyên bố bịa đặt.
10. **Lỗi/Retry:** thiếu thông tin sản phẩm/dịch vụ từ khách → gắn `[CẦN KHÁCH CUNG CẤP]`, không tự bịa thông số kỹ thuật hay chứng chỉ.
11. **Escalation:** mọi nội dung công bố công khai trên `thietkevip.com` hoặc site khách hàng → Founder/khách hàng duyệt trước khi đăng.
12. **Logging:** `project_id`, số trang đã soạn, bộ từ khóa mục tiêu, tokens, chi phí.
13. **Test cases:** 10 kịch bản MP §26 + kiểm tra từ chối bịa thông số kỹ thuật / cam kết thứ hạng.
14. **Lịch sử:** v0.1 2026-12-22 tạo spec.
