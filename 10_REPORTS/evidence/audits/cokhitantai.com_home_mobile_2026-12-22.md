# Website Audit – https://cokhitantai.com/

- Audit ID: 3a5c61422a215866 · Ngày: 2026-12-22T08:08:32.300Z · Agent: A03 · Status: **needs_review**
- Phạm vi: **chỉ 1 trang** (single_page) – không phải audit toàn site
- HTTP 200 · Server: LiteSpeed · robots: robots.txt HTTP 404
- PageSpeed: mobile {"performance":63,"accessibility":72,"best-practices":85,"seo":91} – LCP 2.6 s, CLS 0.798, TBT 0 ms, FCP 1.8 s
- Điểm cơ hội (WF02, 0–30): 20

## Dữ liệu đo được
| Chỉ số | Giá trị |
|---|---|
| Title | Cơ khi Tấn Tài / Thiết Kế - Chế Tạo - Lắp Đặt Máy - M&E |
| Meta description | Cơ khi Tấn Tài Thiết Kế - Chế Tạo - Lắp Đặt Máy - M&E |
| H1 | — |
| Ảnh thiếu alt | 25/45 |
| Script / CSS | 24 / 5 |
| Form / tel / Zalo | 1 / 0 / không |
| Số từ | 1023 |
| WordPress | không phát hiện |
| Generator | — |

## Phát hiện
| ID | Mức | Vấn đề | Bằng chứng | Khuyến nghị | Loại/độ tin cậy |
|---|---|---|---|---|---|
| MOB-VIEWPORT | high | Thiếu meta viewport | Không có meta name=viewport | Thêm width=device-width, initial-scale=1 | measured/high |
| CWV-CLS-POOR | high | CLS cao (mobile, Poor > 0.25) | CLS = 0.798 (mobile) | Khai báo width/height cho ảnh/iframe và dự trữ chiều cao vùng động | measured/high |
| SEO-H1-MISSING | medium | Không có H1 | 0 thẻ H1 | Một H1 nêu rõ giá trị/dịch vụ | measured/high |
| A11Y-IMG-ALT | medium | Ảnh thiếu alt | 25/45 ảnh không có alt | Thêm alt mô tả cho ảnh nội dung | measured/high |
| PERF-SCRIPTS | medium | Nhiều thẻ script | 24 thẻ <script> | Gộp/hoãn script không thiết yếu | observed/medium |
| CWV-LCP-NEEDS-IMPROVEMENT | medium | LCP cần cải thiện (mobile, 2.5–4.0s) | LCP = 2.6s (mobile); LCP 2.6 s, CLS 0.798, TBT 0 ms, FCP 1.8 s | Preload ảnh/font chính trên fold và giảm kích thước CSS ban đầu | measured/high |
| SEO-CANONICAL | low | Thiếu canonical | Không có link rel=canonical | Thêm canonical | measured/high |
| A11Y-LANG | low | Thiếu thuộc tính lang | <html> không có lang | Đặt lang="vi" | measured/high |
| SEO-SCHEMA | low | Không có dữ liệu có cấu trúc | 0 block JSON-LD | Thêm Organization/LocalBusiness schema | measured/high |

> Phát hiện tự động chỉ gồm kiểm tra kỹ thuật. Đánh giá định vị, UX và nội dung cần A04/chuyên gia bổ sung.
