# SEO & Content Standard (v0.1)

- Trạng thái: **Implemented (standard)** · Owner: **A08 SEO & Content** · Cập nhật: 2026-12-22
- Tham chiếu: Master Plan §3.2, §4, A08.

## Quy chuẩn kỹ thuật & nội dung bắt buộc
1. **Cấu trúc trang:** 1 thẻ `<h1>` duy nhất, phân cấp `<h2>–<h3>` mạch lạc; `<title>` 30–65 ký tự chứa dịch vụ & ngành chính; `<meta name="description">` 120–160 ký tự có giá trị cụ thể.
2. **Ngôn ngữ B2B dựa trên bằng chứng:** tập trung vào vấn đề khách hàng, năng lực thực tế, quy trình, dự án đã làm và CTA rõ ràng; **cấm** câu chữ sáo rỗng hoặc cam kết vô căn cứ về thứ hạng/traffic/doanh thu.
3. **Bảo toàn SEO khi Redesign:** xuất toàn bộ danh sách URL cũ có index/backlink trước khi triển khai, lập bảng **301 Redirect** đầy đủ và kiểm thử 100% URL trên staging trước khi go-live.
4. **Dữ liệu có cấu trúc & kỹ thuật:** gắn JSON-LD `Organization` / `LocalBusiness` / `Service` / `FAQPage` hợp lệ; khai báo `canonical`, `lang="vi"`, `alt` mô tả cho ảnh nội dung, `robots.txt` và XML sitemap sạch.
