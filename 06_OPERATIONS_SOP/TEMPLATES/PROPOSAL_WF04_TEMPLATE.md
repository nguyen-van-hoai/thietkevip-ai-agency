# MẪU CHUẨN: ĐỀ XUẤT GIẢI PHÁP & BÁO GIÁ WEBSITE (WF04 SALES PROPOSAL, VISUAL-FIRST)

> **Áp dụng cho:** Toàn bộ đề xuất & báo giá khởi tạo ở `WF04` Sales Proposal (`ProposalService.generate_proposal`) của **THIETKEVIP AI AGENCY**.  
> **Nguồn sinh tự động:** `services/orchestrator/app/proposal_templates.py` (`build_proposal_gdocs_batch`, `build_proposal_visual_specs`) + `services/orchestrator/app/doc_visuals.py` + `services/orchestrator/app/proposal_service.py`.

---

## Cấu trúc 3 phần trực quan — Chốt nhanh phương án trong 3 phút đọc

1. **Khối Tiêu đề & Hộp Trạng thái Phê duyệt:**
   - Tên doanh nghiệp, URL thực tế (link bấm trực tiếp), Mã đề xuất/Phiên bản/Audit ID đã duyệt (`approved`) + Callout phân tách rõ `⏳ BẢN NHÁP CHỜ FOUNDER DUYỆT` vs `✅ ĐỀ XUẤT ĐÃ PHÊ DUYỆT NỘI BỘ`.
2. **📊 Phần 1 — Chẩn đoán Hiện trạng Website (Bằng chứng Đo thật):**
   - **Hình ảnh 1 (`prop_audit_health.png`):** 4 thẻ KPI (`Hiệu năng Mobile`, `Nhảy bố cục CLS`, `Tổng phát hiện kỹ thuật`, `Điểm cơ hội cải thiện`) + Biểu đồ thanh ngang 4 chỉ số Google PageSpeed Mobile (tô màu theo ngưỡng chuẩn Google) + Bảng Core Web Vitals (`LCP / CLS / FCP / TBT`) & thanh phân bổ mức độ lỗi. Nếu chưa đo PSI, hiển thị thẻ minh bạch *"không ước đoán điểm"*.
   - **Bảng 4 cột tối giản tô màu mức độ:** Top 6 lỗi ưu tiên cao nhất kèm bằng chứng thực tế và hướng khắc phục.
3. **💎 Phần 2 — Phương án Giải pháp & Báo giá Dự kiến:**
   - **Hình ảnh 2 (`prop_solution_options.png`):** 2 thẻ đặt cạnh nhau để khách hàng dễ ra quyết định — **Phương án Khuyến nghị chính** (gói `RDS-1/RDS-2/AUD-2` kèm đơn giá & tiến độ) và **Lựa chọn Giảm rủi ro `AUD-2` (3.000.000 ₫ — trừ 100% vào hợp đồng Redesign trong 30 ngày)** + Dải lộ trình `M1 → M7` + Dải tùy chọn **Website Care Business (1.000.000 ₫/tháng)**.
   - **Bảng chi tiết báo giá 5 cột:** Tách rõ từng hạng mục (`RDS-1`, `ADD-TPL`, `ADD-MIG`) và dòng tổng chi phí dự kiến (chưa VAT) tô nền xanh nổi bật.
4. **🛡️ Phần 3 — 10 Ranh giới Dịch vụ Minh bạch (MP §3.2) & Bước tiếp theo:**
   - **Hình ảnh 3 (`prop_boundaries_next.png`):** Lưới **10 ô biểu tượng (2×5)** thay toàn bộ đoạn văn bản dài, thể hiện đủ 10 ranh giới bắt buộc (Template, Migrate, 2 vòng sửa UI, Tích hợp, SEO & 301 Redirect, Hosting/Domain, Tư liệu khách gửi, Tiến độ, Bảo hành 3 tháng, Change Request 500.000 ₫/giờ) + Sơ đồ **3 bước tiếp theo** không ràng buộc.
   - Hộp cảnh báo màu hổ phách cam kết trung thực (không cam kết vô căn cứ thứ hạng/lưu lượng/doanh thu) + Khung liên hệ & chọn phương án 2 bên.
