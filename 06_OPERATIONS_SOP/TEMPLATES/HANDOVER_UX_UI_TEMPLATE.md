# MẪU CHUẨN: TÀI LIỆU BÀN GIAO DỰ ÁN WEBSITE & HỆ THỐNG UX/UI

> **Áp dụng cho:** Toàn bộ dự án Giai đoạn 2 (`WF07` UX/UI → `WF09` QA → Bàn giao sang GĐ3 Bảo trì) của **THIETKEVIP AI AGENCY**.  
> **Nguồn sinh tự động:** `services/orchestrator/app/handover_templates.py` (tự động xuất Google Docs chuẩn thiết kế bảng màu Navy `#0F2942`, phông `Roboto`, căn chỉnh cột tự động, không chứa mật khẩu văn bản thuần).

---

## Cấu trúc 8 phần tiêu chuẩn bàn giao khách hàng B2B

1. **Khối Tiêu đề, Thông tin Hợp đồng & Callout Trạng thái:**
   - Tên khách hàng, Domain Production, Mã dự án (`PRJ-*`), Hợp đồng (`CTR-*`), Gói dịch vụ, Ngày bàn giao.
   - Hộp cảnh báo minh bạch tách rõ **Dự án Mô phỏng** (`#FEF7E0`) vs **Dự án Chính thức đã Nghiệm thu** (`#E6F4EA`).
2. **Tổng quan Dự án & Bảng Hồ sơ Liên kết:**
   - Gắn hyperlink trực tiếp tới: Website Production, Staging, Thư mục Google Drive 5 cấp, Project Brief (M1), Đặc tả Thiết kế UX/UI (M2–M3), và Quyết định Phê duyệt Gate 3 (`APR-*`) + Báo cáo QA Pass (`QA-*`).
3. **Bàn giao Kiến trúc Trải nghiệm (UX) & Hệ thống Giao diện (UI Design System):**
   - Đối chiếu trực tiếp các phát hiện Audit đầu vào đã khắc phục (`MOB-VIEWPORT`, `SEO-H1-MISSING`, `A11Y-IMG-ALT`, `SEO-CANONICAL`, `A11Y-LANG`, `SEO-SCHEMA`, `CLS`, `LCP`).
   - **2.1. Bảng Kiến trúc Thông tin (Sitemap) & Danh mục Màn hình** (mục tiêu UX, nội dung trọng tâm, CTA chính, trạng thái bàn giao) + Hộp nổi bật Luồng chuyển đổi B2B 5 bước.
   - **2.2. Bảng Hệ thống Thiết kế (Design Tokens):** Bảng màu thương hiệu (WCAG 2.1 AA ≥ 4.5:1), Kiểu chữ (Typography), Lưới & Breakpoints (`375 / 768 / 1280px`), Thư viện Component chuẩn và Quy chuẩn Core Web Vitals tích hợp trong UI.
4. **Tiến độ 7 Mốc Triển khai (M1–M7) & Lịch sử Kiểm thử Độc lập (QA – A09):**
   - Bảng hoàn thành 7 mốc có mã màu xanh/vàng + bảng chi tiết từng vòng kiểm thử độc lập của A09 (minh bạch lỗi phát hiện và bằng chứng đã sửa đạt chuẩn).
5. **Cấu hình Kỹ thuật, Bảo mật & SEO Bàn giao:**
   - Theme/Child Theme, danh sách Plugin tối giản, số lượng `301 Redirects` bảo toàn SEO, cấu hình Hardening & Core Web Vitals.
6. **Danh mục Tài sản, Quyền Sở hữu & Bàn giao Tài khoản:**
   - Hộp cảnh báo đỏ (`#FCE8E6`): **tuyệt đối không lưu mật khẩu văn bản thuần** trong tài liệu; bàn giao qua kênh bảo mật 1 lần và đổi mật khẩu + bật 2FA trong 24h.
   - Bảng kiểm kê quyền sở hữu mã nguồn, tài sản UX/UI, bản sao lưu gốc (Pre-launch Backup), tài khoản Admin, Hosting/DNS/SSL/Analytics.
7. **Hướng dẫn Quản trị Nội dung Nhanh cho Khách hàng (Mini-SOP):**
   - 4 quy tắc thực chiến cho đội ngũ khách hàng: chuẩn hóa ảnh (`WebP/JPG ≤ 200KB`, tỷ lệ `4:3`, Alt tiếng Việt), giữ cấu trúc Heading (1 H1), quy trình xử lý yêu cầu báo giá, và nguyên tắc an toàn không tự cài plugin / cập nhật lõi lớn khi chưa sao lưu.
8. **Chính sách Bảo hành 90 ngày, Giám sát GĐ3 (`WF10`), Vòng lặp Nâng cấp GĐ4 (`WF12`) & Biên bản Ký xác nhận Nghiệm thu 2 bên.**
