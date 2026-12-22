# Website Audit – https://thietkevip.com/

- Audit ID: aec87c9d513d8438 · Ngày: 2026-12-22T09:13:32.842Z · Agent: A03 · Status: **needs_review**
- Phạm vi: **chỉ 1 trang** (single_page) – không phải audit toàn site
- HTTP 200 · Server: LiteSpeed · robots: allowed
- PageSpeed: mobile {"performance":78,"accessibility":96,"best-practices":96,"seo":100} – LCP 5.2 s, CLS 0, TBT 10 ms, FCP 1.7 s
- Điểm cơ hội (WF02, 0–30): 10

## Dữ liệu đo được
| Chỉ số | Giá trị |
|---|---|
| Title | ThietKeVIP – Thiết kế website, Hosting & Email doanh nghiệp |
| Meta description | Website chuyên nghiệp. Hạ tầng ổn định. Một đối tác đồng hành. Giải pháp UX/UI, WordPress, tên miền, hosting, email doanh nghiệp và chăm sóc website cho SME Việt Nam. |
| H1 | Website chuyên nghiệp. Hạ tầng ổn định. Một đối tác đồng hành. |
| Ảnh thiếu alt | 0/22 |
| Script / CSS | 24 / 5 |
| Form / tel / Zalo | 1 / 1 / có |
| Số từ | 3103 |
| WordPress | có (theme: astra; plugins: wpforms-lite) |
| Generator | Elementor 4.4.1; features: e_font_icon_svg, additional_custom_breakpoints; settings: css_print_method-external, google_font-enabled, font_display-swap |

## Phát hiện
| ID | Mức | Vấn đề | Bằng chứng | Khuyến nghị | Loại/độ tin cậy |
|---|---|---|---|---|---|
| CWV-LCP-POOR | high | LCP chậm (mobile, ngưỡng Poor > 4.0s) | LCP = 5.2s (mobile); LCP 5.2 s, CLS 0, TBT 10 ms, FCP 1.7 s | Tối ưu ảnh hero (WebP, preload, bỏ lazy-load ảnh trên fold), giảm render-blocking CSS/JS và bật tối ưu LiteSpeed Cache | measured/high |
| PERF-SCRIPTS | medium | Nhiều thẻ script | 24 thẻ <script> | Gộp/hoãn script không thiết yếu | observed/medium |

> Phát hiện tự động chỉ gồm kiểm tra kỹ thuật. Đánh giá định vị, UX và nội dung cần A04/chuyên gia bổ sung.
