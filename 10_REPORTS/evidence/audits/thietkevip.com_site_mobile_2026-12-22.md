# Multi-Page Website Audit – https://thietkevip.com

- Audit ID: 8e61eda49ae98667 · Ngày: 2026-12-22T07:37:25.493Z · Agent: A03 · Status: **needs_review**
- Phạm vi: **13/13 URL từ sitemap** (chế độ `sitemap_all_discovered`; 13/13 trang đo PSI `mobile`)
- Điểm cơ hội tổng hợp (WF02, 0–30): **10**
- Sitemaps đã kiểm tra: https://thietkevip.com/wp-sitemap.xml, https://thietkevip.com/wp-sitemap-posts-page-1.xml

## Tổng hợp từng trang
| Đường dẫn | HTTP | Perf | LCP | SEO | A11y | Form | H1 | Findings |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| /chinh-sach-quyen-rieng-tu/ | 200 | 98 | 1.7s | 100 | 95 | 0 | 1 | 2 (0 high+) |
| / | 200 | 80 | 5.2s | 100 | 96 | 1 | 1 | 2 (1 high+) |
| /gioi-thieu-thietkevip-com/ | 200 | 81 | 5.0s | 100 | 94 | 0 | 1 | 3 (1 high+) |
| /dich-vu/ | 200 | 81 | 4.9s | 100 | 95 | 0 | 1 | 3 (1 high+) |
| /thiet-ke-website/ | 200 | 81 | 4.9s | 100 | 94 | 0 | 1 | 3 (1 high+) |
| /ten-mien-hosting/ | 200 | 76 | 5.1s | 100 | 95 | 0 | 1 | 3 (1 high+) |
| /cham-soc-website/ | 200 | 81 | 4.9s | 100 | 94 | 0 | 1 | 3 (1 high+) |
| /lien-he/ | 200 | 80 | 5.1s | 100 | 95 | 1 | 2 | 4 (1 high+) |
| /bang-gia/ | 200 | 82 | 4.8s | 100 | 95 | 0 | 2 | 4 (1 high+) |
| /giai-phap-website-dien-mat-troi/ | 200 | 80 | 5.2s | 100 | 94 | 0 | 2 | 4 (1 high+) |
| /giai-phap-website-xay-dung/ | 200 | 79 | 5.0s | 100 | 94 | 0 | 2 | 4 (1 high+) |
| /email-doanh-nghiep/ | 200 | 81 | 4.9s | 100 | 94 | 0 | 2 | 4 (1 high+) |
| /dieu-khoan-dich-vu/ | 200 | 82 | 4.8s | 100 | 95 | 0 | 2 | 4 (1 high+) |

## Tổng hợp phát hiện toàn site
| ID | Mức | Vấn đề | Phạm vi ảnh hưởng | Khuyến nghị |
|---|---|---|---|---|
| CWV-LCP-POOR | high | LCP chậm (mobile, ngưỡng Poor > 4.0s) | 12/13 trang (/, /gioi-thieu-thietkevip-com/, /dich-vu/, /thiet-ke-website/, /ten-mien-hosting/, …) | Tối ưu ảnh hero (WebP, preload, bỏ lazy-load ảnh trên fold), giảm render-blocking CSS/JS và bật tối ưu LiteSpeed Cache |
| CRO-NO-FORM | medium | Không có form trên trang | 11/13 trang (/chinh-sach-quyen-rieng-tu/, /gioi-thieu-thietkevip-com/, /dich-vu/, /thiet-ke-website/, /ten-mien-hosting/, …) | Thêm form yêu cầu báo giá |
| PERF-SCRIPTS | medium | Nhiều thẻ script | 2/13 trang (/, /lien-he/) | Gộp/hoãn script không thiết yếu |
| SEO-SCHEMA | low | Không có dữ liệu có cấu trúc | 12/13 trang (/chinh-sach-quyen-rieng-tu/, /gioi-thieu-thietkevip-com/, /dich-vu/, /thiet-ke-website/, /ten-mien-hosting/, …) | Thêm Organization/LocalBusiness schema |
| SEO-H1-MULTI | low | Nhiều H1 | 6/13 trang (/lien-he/, /bang-gia/, /giai-phap-website-dien-mat-troi/, /giai-phap-website-xay-dung/, /email-doanh-nghiep/, …) | Giữ một H1 |

> Số liệu hiệu năng chỉ báo cáo cho trang đã đo thật qua PageSpeed Insights API; không suy diễn cho trang chưa đo.
