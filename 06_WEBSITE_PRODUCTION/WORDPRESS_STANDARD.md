# WordPress Engineering & Performance Standard (v0.1)

- Trạng thái: **Implemented (standard)** · Owner: **A07 Web Development** · Cập nhật: 2026-12-22
- Áp dụng cho: `thietkevip.com` và toàn bộ dự án WordPress Redesign của khách hàng (WF08).

## 1. Môi trường & Quy tắc triển khai (MP §8, §9)
- Bắt buộc phát triển và kiểm thử trên **môi trường Staging** trước; cấm chỉnh sửa trực tiếp trên Production.
- Chỉ đưa lên Production khi có: (1) báo cáo `Pass` độc lập từ A09 QA, (2) backup đầy đủ DB + `wp-content` ngay trước lúc triển khai, và (3) `approval_id` có `status = approved` từ Founder (`action_type = "prod_deploy"`).

## 2. Kiến trúc theme & plugin tối giản
- Ưu tiên Block Theme / Astra + child theme sạch, hạn chế tối đa plugin thừa để giảm số `<script>` và kích thước DOM.
- Mọi plugin trả phí/miễn phí phải ghi vào bảng phụ thuộc bàn giao (tên, phiên bản, mục đích, tình trạng bản quyền).
- Tuyệt đối không dùng theme/plugin nulled/crack.

## 3. Tiêu chuẩn hiệu năng & Core Web Vitals (rút kinh nghiệm từ audit 13 trang `thietkevip.com`)
- Mục tiêu trên di động (Mobile PageSpeed Insights): **LCP ≤ 2,5s**, **CLS ≤ 0,1**, **TBT ≤ 200ms**.
- Ảnh hero above-the-fold: định dạng WebP/AVIF, khai báo rõ `width`/`height`, **tắt lazy-load**, dùng `fetchpriority="high"` + `<link rel="preload">`.
- Font chữ: tự host (local WOFF2), `font-display: swap`, preload trọng số chính; tối đa 2 họ font.
- Cache & tài nguyên: dùng LiteSpeed Cache (trên máy chủ LiteSpeed) hoặc cache tương đương, bật Critical CSS/defer JS không thiết yếu và kiểm tra lại form/menu sau khi bật.

## 4. Tiêu chuẩn bảo mật & SEO kỹ thuật
- Bắt buộc HTTPS + redirect 301 nhất quán (non-www / www).
- Tắt chỉnh sửa file từ WP Admin (`DISALLOW_FILE_EDIT = true`), giới hạn đăng nhập, bảo vệ form bằng anti-spam/reCAPTCHA và cấu hình SMTP chuẩn (SPF/DKIM).
- Giữ nguyên URL cũ hoặc lập đầy đủ bảng **301 Redirect** khi thay đổi cấu trúc trang; 1 thẻ `<h1>` duy nhất mỗi trang; gắn JSON-LD `Organization` / `LocalBusiness` / `Service`.
