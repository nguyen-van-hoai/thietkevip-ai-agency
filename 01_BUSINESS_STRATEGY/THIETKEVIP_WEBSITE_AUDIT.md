# thietkevip.com – Audit & Improvement Backlog (Draft v0.1)

- Phạm vi đã kiểm tra: **chỉ trang chủ** (HTML) + robots.txt + sitemap. Không phải full-site audit.
- Evidence: 10_REPORTS/evidence/E2_thietkevip_homepage_inspection.md
- Hiệu năng: **chưa đo** (PSI 429).

## Phát hiện
| # | Vấn đề | Bằng chứng | Mức | Tác động | Khuyến nghị | Độ khó | Độ tin cậy |
|---|---|---|---|---|---|---|---|
| F1 | Định vị lệch với chiến lược: hero nói "Website + Hạ tầng + Email", không có Audit/Redesign | H1, title, 4 nhóm H3 ngang hàng | High | Không thu hút khách có web cũ (ICP chính) | Hero mới: "Thiết kế lại website theo mục tiêu kinh doanh" + CTA "Nhận audit" | Thấp | Cao (đo) |
| F2 | Không có trang Audit / Redesign | Sitemap 13 trang, không có | High | Không có sản phẩm đầu phễu | Tạo /audit-website, /thiet-ke-lai-website | TB | Cao |
| F3 | Không có case study/portfolio | Sitemap không có post/portfolio | High | Claim "10 năm UX/UI" thiếu bằng chứng → giảm tin cậy B2B | 3 case study trước–sau | TB | Cao |
| F4 | Không có blog/nội dung SEO | Chỉ wp-sitemap-posts-page | Medium | Không có traffic tự nhiên theo niche | Lịch 2 bài/tháng | TB | Cao |
| F5 | 24 thẻ script + Elementor + Astra | Đếm HTML | Medium | Có thể chậm trên mobile (chưa xác minh) | Đo PSI; giảm script, LiteSpeed Cache tối ưu | TB | Thấp (chưa đo) |
| F6 | Tốt: meta description, canonical, viewport, 22/22 ảnh có alt, 1 H1, JSON-LD | Đo | — | — | Giữ nguyên | — | Cao |
| F7 | Trang chủ dài (~3.100 từ), nhiều nhóm dịch vụ cạnh tranh sự chú ý | Đếm từ + cấu trúc H2 | Medium | Loãng thông điệp | Rút gọn, đưa hosting/email xuống phần phụ | Thấp | TB (đánh giá chuyên gia) |
| F8 | CTA chính là "Nhận tư vấn"/Zalo, chưa có lead magnet | Text trang | Medium | Tỷ lệ để lại thông tin thấp (giả định) | Form "Kiểm tra website miễn phí 3 lỗi" → upsell AUD | Thấp | TB |

## Backlog ưu tiên (cần Founder duyệt trước khi sửa production – MP §9)
| ID | Việc | Ưu tiên | Phase |
|---|---|---|---|
| TKV-01 | Viết lại hero + title/meta theo định vị redesign | P0 | 1–2 |
| TKV-02 | Trang /audit-website (gói AUD-1/2 + form) | P0 | 2 |
| TKV-03 | Trang /thiet-ke-lai-website | P0 | 2 |
| TKV-04 | 3 case study | P1 | 2–3 |
| TKV-05 | Đo PSI mobile/desktop, tối ưu CWV | P1 | 2 |
| TKV-06 | Kết nối form → CRM Firestore (WF02) | P1 | 3 |
| TKV-07 | Blog niche | P2 | 3+ |
| TKV-08 | Audit đầy đủ 13 trang (A03 khi engine xong) | P1 | 3 |
| TKV-09 | /bang-gia/: thêm form báo giá, giữ 1 H1, thêm schema (phát hiện bởi audit engine 2026-12-22) | P1 | 2 |
