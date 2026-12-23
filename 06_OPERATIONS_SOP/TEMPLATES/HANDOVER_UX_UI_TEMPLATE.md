# MẪU CHUẨN: TÀI LIỆU BÀN GIAO DỰ ÁN WEBSITE & HỆ THỐNG UX/UI (VISUAL-FIRST)

> **Áp dụng cho:** Toàn bộ dự án Giai đoạn 2 (`WF07` UX/UI → `WF09` QA → Bàn giao sang GĐ3 Bảo trì) của **THIETKEVIP AI AGENCY**.  
> **Nguồn sinh tự động:** `services/orchestrator/app/handover_templates.py` + `services/orchestrator/app/doc_visuals.py` (tự động kết xuất biểu đồ, sơ đồ & ảnh giao diện 2× Retina PNG rồi nhúng vào Google Docs theo phong cách đơn giản, trực quan, dễ hiểu cho chủ doanh nghiệp).

---

## Nguyên tắc thiết kế: Đầy đủ thông tin chính · Giảm chữ · Tăng biểu tượng, hình ảnh & biểu đồ

1. **Khối Tiêu đề & Hộp Trạng thái Gọn (1 màn hình đầu):**
   - Tên khách hàng, link Production sống, Mã dự án/Hợp đồng/Gói/Ngày + Callout minh bạch tách rõ `⚠️ DỰ ÁN MÔ PHỎNG` vs `✅ ĐÃ NGHIỆM THU`.
2. **🎯 Phần 1 — Tổng quan Bàn giao & Liên kết Chính thức:**
   - **Hình ảnh 1 (`ho_overview.png`):** 4 thẻ KPI lớn (`7/7 Mốc`, `6/6 QA Đạt`, `7 Trang`, `Bảo hành 90 ngày`) + thanh tiến trình 7 mốc (`M1 → M7`) trực quan thay bảng chữ dài.
   - **Bảng liên kết gọn:** Hyperlink sống tới Website Production, Staging, Thư mục Drive 5 cấp, Project Brief (M1), Đặc tả UX/UI (M2–M3), và quyết định Gate 3 + QA.
3. **🎨 Phần 2 — Kiến trúc UX/UI, Bảng màu & Cấu hình Kỹ thuật:**
   - **Hình ảnh 2 (`ux_system.png`):** Sơ đồ cây 7 màn hình (Sitemap), phễu chuyển đổi 4 bước B2B, **ô màu thương hiệu thực tế (Color Swatches + WCAG AA)**, mẫu phông chữ `Aa` và biểu tượng 3 màn hình Responsive (`375 / 768 / 1280px`).
   - **Hình ảnh 3 (`device_showcase.png`):** Ảnh chụp giao diện trực quan trên **Máy tính (1280px) & Điện thoại (390px)**.
   - **Bảng cấu hình kỹ thuật ngắn (4 dòng):** Theme/Build, Plugin cốt lõi, số lượng `301 Redirects`, Bảo mật & CWV.
4. **✅ Phần 3 — Kiểm thử QA Độc lập, Hướng dẫn Nhanh & Bảo hành:**
   - **Hình ảnh 4 (`ho_qa_care.png`):** Bảng chứng nhận QA A09 (`6/6` badge xanh), 4 thẻ biểu tượng hướng dẫn quản trị nhanh (`Ảnh ≤ 200KB 4:3`, `1 thẻ H1`, `Phản hồi < 2h`, `Không tự cài Plugin lạ`) và sơ đồ chu trình hậu mãi (`🛡️ Bảo hành 90 ngày 0 ₫` → `📡 GĐ3 Giám sát` ⇄ `🔧 GĐ4 Nâng cấp`).
5. **🔐 Phần 4 — Bàn giao Tài sản, Bảo mật Tài khoản & Chữ ký Nghiệm thu:**
   - Callout đỏ `🔒 QUY TẮC BẢO MẬT`: tuyệt đối không ghi mật khẩu trong tài liệu; đổi mật khẩu & bật 2FA trong 24h.
   - Bảng kiểm kê 5 tài sản sở hữu mã màu + Bảng ký xác nhận 2 bên.
