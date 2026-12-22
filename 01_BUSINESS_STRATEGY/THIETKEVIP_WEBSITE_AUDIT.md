# thietkevip.com – Full 13-Page Technical & CWV Audit + Improvement Backlog (v0.2)

- Ngày đo: **2026-12-22** · Agent: **A03** (`services/audit-engine`)
- Phạm vi: **13/13 URL trong `wp-sitemap-posts-page-1.xml`**, đo HTML + **PageSpeed Insights API (Mobile)** thật trên cả 13 trang (0 lỗi).
- Evidence: [thietkevip.com_site_mobile_2026-12-22.md](../10_REPORTS/evidence/audits/thietkevip.com_site_mobile_2026-12-22.md) · [E2_thietkevip_homepage_inspection.md](../10_REPORTS/evidence/E2_thietkevip_homepage_inspection.md)

## 1. Tóm tắt số liệu đo thật (Mobile PageSpeed Insights)
- **Tất cả 13/13 trang:** HTTP `200`, Lighthouse **SEO = 100/100**, **Accessibility = 94–96/100**, **CLS = 0**.
- **12/13 trang dùng Elementor:** Mobile Performance **76–82**, **LCP = 4,8s – 5,2s** (ngưỡng **Poor > 4,0s** theo Core Web Vitals).
- **Trang đối chứng (`/chinh-sach-quyen-rieng-tu/`, trang WordPress thuần):** Performance **98**, **LCP = 1,7s** → bằng chứng mạnh cho thấy nguyên nhân chậm LCP đến từ lớp giao diện/CSS/asset Elementor trên vùng above-the-fold.

## 2. Phát hiện chi tiết (đã tách rõ dữ liệu đo vs đánh giá chuyên gia)
| # | Vấn đề | Bằng chứng | Loại / Tin cậy | Mức | Tác động | Khuyến nghị | Độ khó |
|---|---|---|---|---|---|---|---|
| F1 | Định vị lệch chiến lược: hero bán "Website + Hạ tầng + Email", chưa có Audit/Redesign | H1, title, 4 nhóm H3 ngang hàng trên `/` | Observed / Cao | High | Không hút đúng ICP có web cũ cần redesign | Hero mới: "Thiết kế lại website theo mục tiêu kinh doanh" + CTA "Nhận audit" | Thấp |
| F2 | Chưa có trang dịch vụ Audit / Redesign | 0/13 trang sitemap | Measured / Cao | High | Thiếu sản phẩm đầu phễu AUD-1/2 | Tạo `/audit-website` và `/thiet-ke-lai-website` | TB |
| F3 | Không có case study / portfolio | 0 bài viết / portfolio trong sitemap | Measured / Cao | High | Claim "10 năm UX/UI" thiếu bằng chứng B2B | Xuất bản tối thiểu 3 case study trước–sau | TB |
| F4 | **LCP di động chậm (4,8–5,2s) trên 12/13 trang** | PSI Mobile đo 13/13 trang (`CWV-LCP-POOR`); trang thuần chỉ 1,7s | **Measured / Cao** | **High** | Tăng tỷ lệ thoát di động và giảm uy tín khi bán dịch vụ tối ưu tốc độ | Preload ảnh/font above-the-fold, tắt lazy-load hero, tối ưu CSS Critical & LiteSpeed Cache | TB |
| F5 | **11/13 trang không có biểu mẫu liên hệ (`<form>`)** | Chỉ `/` và `/lien-he/` có form; `/bang-gia/`, `/thiet-ke-website/`, `/giai-phap-website-xay-dung/`, `/giai-phap-website-dien-mat-troi/` đều `0 form` | **Measured / Cao** | Medium | Khách ở trang giá và trang ngành không thể gửi yêu cầu báo giá tại chỗ | Nhúng form báo giá ngắn (3 trường) vào cuối trang giá và các trang dịch vụ/ngành | Thấp |
| F6 | **12/13 trang thiếu JSON-LD Schema** | Chỉ `/` có 2 block JSON-LD; 12 trang còn lại = 0 | **Measured / Cao** | Low | Giảm tín hiệu thực thể doanh nghiệp & dịch vụ cho Google | Gắn Organization/Service/FAQ schema toàn site qua plugin/theme | Thấp |
| F7 | **6/13 trang có 2 thẻ `<h1>`** | `/lien-he/`, `/bang-gia/`, `/giai-phap-website-dien-mat-troi/`, `/giai-phap-website-xay-dung/`, `/email-doanh-nghiep/`, `/dieu-khoan-dich-vu/` | **Measured / Cao** | Low | Cấu trúc tiêu đề chưa chuẩn | Đổi thẻ H1 phụ thành H2 hoặc `<p>` | Thấp |
| F8 | Trang `/` và `/lien-he/` tải >20 thẻ `<script>` (24 thẻ trên `/`) | Đếm HTML (`PERF-SCRIPTS`) | Observed / TB | Medium | Tăng tải JS trên di động | Hoãn (defer/delay) script không thiết yếu | TB |
| F9 | Chưa có blog/nội dung SEO theo niche | Chỉ có `wp-sitemap-posts-page-1.xml` | Measured / Cao | Medium | Chưa có lưu lượng tự nhiên dài hạn | Lịch 2 bài/tháng cho ngành XD & điện mặt trời | TB |
| F10 | Điểm tốt giữ nguyên: SEO 100/100, A11y 94–96/100, 22/22 ảnh trang chủ có `alt`, HTTPS, CLS = 0 | PSI + HTML 13/13 trang | **Measured / Cao** | — | Nền tảng kỹ thuật cơ bản sạch | Duy trì khi redesign | — |

## 3. Backlog cải thiện ưu tiên (chỉ sửa production sau khi Founder duyệt – MP §9)
| ID | Hạng mục | Ưu tiên | Phase |
|---|---|---|---|
| TKV-01 | Viết lại hero + title/meta `/` theo định vị Business-driven Website Redesign | P0 | 1–2 |
| TKV-02 | Tạo trang `/audit-website` (gói AUD-1/2 + form đặt lịch) | P0 | 2 |
| TKV-03 | Tạo trang `/thiet-ke-lai-website` | P0 | 2 |
| TKV-04 | Tối ưu Mobile LCP từ 4,8–5,2s xuống ≤2,5s trên 12 trang Elementor (preload hero/font, LiteSpeed Cache, defer JS) | **P0** | 2 |
| TKV-05 | Nhúng form báo giá ngắn vào `/bang-gia/`, `/thiet-ke-website/`, `/giai-phap-website-xay-dung/`, `/giai-phap-website-dien-mat-troi/` | P1 | 2 |
| TKV-06 | Sửa 2 thẻ H1 → 1 H1 trên 6 trang & bổ sung JSON-LD Organization/Service toàn site | P1 | 2 |
| TKV-07 | Chuẩn bị & đăng 3 case study trước–sau | P1 | 2–3 |
| TKV-08 | Kết nối WPForms → CRM Firestore (WF02) | P1 | 3 |
| TKV-09 | Triển khai blog theo niche (XD, điện mặt trời, B2B) | P2 | 3+ |
