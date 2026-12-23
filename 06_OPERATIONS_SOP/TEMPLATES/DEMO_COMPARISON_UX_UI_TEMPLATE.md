# MẪU CHUẨN: BÁO CÁO PHÂN TÍCH UX/UI & SO SÁNH BẢN REDESIGN DEMO (VISUAL-FIRST)

> **Áp dụng cho:** Toàn bộ hồ sơ tiếp cận khách hàng B2B ở Giai đoạn 1 (`DemoService.finalize`, `scripts/run_stage1_demo.py`).  
> **Nguồn sinh tự động:** `services/orchestrator/app/comparison_templates.py` + `services/orchestrator/app/doc_visuals.py` (tự động vẽ biểu đồ điểm Google PageSpeed, chụp ảnh so sánh Trước/Sau thật và nhúng trực tiếp vào Google Docs).

---

## Nguyên tắc thiết kế: Đọc hiểu trong 60 giây · 100% số liệu đo thật · Không bịa đặt

1. **Khối Tiêu đề & Liên kết Sống:**
   - Tên doanh nghiệp, link Website hiện tại, link Bản Demo đề xuất (riêng tư `noindex`), ngày đo, ngành & nhóm khách mua chính.
2. **📈 Phần 1 — Kết quả Đo lường Thực tế trên Di động:**
   - **Hình ảnh 1 (`cmp_scores.png`):** 4 thẻ KPI chênh lệch nổi bật (`Performance`, `Accessibility`, `CLS`, `Điểm rủi ro`) + **Biểu đồ cột ngang so sánh Trước vs Sau** (thang 100) + 3 thẻ tốc độ thực tế (`LCP`, `CLS`, `Số lỗi`).
   - Callout xanh giải thích minh bạch lý do điểm SEO bản demo bị trừ do chủ đích gắn thẻ `noindex`.
3. **🖼️ Phần 2 — Trực quan Trước & Sau Redesign:**
   - **Hình ảnh 2 (`cmp_before_after.png`):** Hai khung trình duyệt đặt song song hiển thị **ảnh chụp thật** của Website hiện tại (viền đỏ + 3 điểm hạn chế) vs Bản Redesign Demo mới (viền xanh + 3 điểm vượt trội).
4. **🔍 Phần 3 — Chẩn đoán Lỗi & Lộ trình Nâng cấp:**
   - Bảng chẩn đoán ngắn gọn mã màu biểu tượng (`🔴 CAO`, `🟡 TRUNG BÌNH`, `⚪ THẤP` → `✅ Đã khắc phục` / `🔧 Khi go-live`) + dải danh mục sản phẩm/dịch vụ đã tái cấu trúc.
   - **Hình ảnh 3 (`cmp_ux_roadmap.png`):** 6 thẻ biểu tượng nâng cấp UX/UI B2B + Sơ đồ Lộ trình Hợp tác 3 Bước (`Trao đổi 20 phút` → `Triển khai & QA GĐ2` → `Bảo trì GĐ3 ⇄ Nâng cấp GĐ4`).
5. **🛡️ Phần 4 — Phù hợp Doanh nghiệp & Cam kết Minh bạch:**
   - 3 gạch đầu dòng ngắn phù hợp ngành + Hộp cam kết trung thực (`0% bịa số liệu`, công bố số vị trí `[Cần khách cung cấp]`, link demo `noindex` miễn phí 30 ngày).
