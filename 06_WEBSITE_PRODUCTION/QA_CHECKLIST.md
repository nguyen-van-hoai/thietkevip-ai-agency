# Website QA & Release Checklist (v0.1)

- Trạng thái: **Implemented (standard)** · Owner: **A09 QA & Testing** · Cập nhật: 2026-12-22
- Áp dụng cho mọi bản dựng staging trước khi đề xuất phát hành (WF09, MP §14).

## 1. Luồng chức năng & Chuyển đổi (Bắt buộc Pass 100%)
- [ ] Toàn bộ menu điều hướng chính, chân trang, liên kết nội bộ không có lỗi 404/5xx.
- [ ] Biểu mẫu liên hệ/báo giá gửi thành công qua SMTP, nhận đúng email thông báo, có thông báo phản hồi rõ cho người dùng và có kiểm tra dữ liệu nhập.
- [ ] Nút gọi điện (`tel:`), Zalo và các CTA chính hoạt động trên di động thật.

## 2. Responsive & Giao diện
- [ ] Kiểm tra 3 breakpoint tối thiểu: **375px** (mobile), **768px** (tablet), **1280px+** (desktop) — không tràn ngang (`overflow-x`), không che chữ/nút.
- [ ] Nhất quán font chữ, kích thước tiêu đề, khoảng cách và nhận diện thương hiệu với bản UI đã đóng băng (A06).

## 3. SEO & Khả năng truy cập (Accessibility)
- [ ] Mỗi trang công khai có đúng **1 thẻ `<h1>`**, `<title>` (30–65 ký tự), `meta description`, `canonical`, `lang="vi"` và không dính `noindex` ngoài ý muốn.
- [ ] Ảnh nội dung có `alt` đầy đủ; độ tương phản chữ/nền đạt tối thiểu WCAG AA.
- [ ] Bảng **301 Redirect** hoạt động đúng cho mọi URL cũ quan trọng; JSON-LD hợp lệ; `robots.txt` và sitemap truy cập được.

## 4. Hiệu năng & Bảo mật
- [ ] Đo thật bằng công cụ A03 (`services/audit-engine` + PageSpeed Insights API Mobile & Desktop): mục tiêu Mobile LCP ≤ 2,5s, CLS ≤ 0,1, không có lỗi console JS.
- [ ] HTTPS hợp lệ, không mixed content, tắt debug/error display, không lộ thông tin nhạy cảm/version không cần thiết.
- [ ] Đã kiểm tra có bản sao lưu trước release và quy trình khôi phục hoạt động.

## 5. Quyết định phát hành
- **Pass:** 0 lỗi Critical/High, đủ bằng chứng ảnh/số đo thật → trình Founder duyệt `prod_deploy`.
- **Fail / Conditional:** Ghi lỗi có bước tái lập vào defect list, trả A07 khắc phục và kiểm thử lại độc lập.
