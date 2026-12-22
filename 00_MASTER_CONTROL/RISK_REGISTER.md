# Risk Register

| ID | Risk | Probability | Impact | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| RISK-001 | Nhu cầu "redesign/audit" có thể thấp hơn nhu cầu "làm web mới giá rẻ" tại VN | Medium | High | Customer discovery 5–10 cuộc gọi trong tuần 1–2; A/B landing Audit | Founder | Open |
| RISK-002 | Cạnh tranh giá với agency lớn (Mona, Bizfly) và freelancer giá rẻ | High | Medium | Định vị evidence-based audit + niche B2B; không đua giá | Founder | Open |
| RISK-003 | Thu thập dữ liệu lead vi phạm Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân | Medium | High | Chỉ lưu dữ liệu doanh nghiệp công khai (`is_personal=false`); retention 12–24 tháng; outreach cần duyệt (`DATA_GOVERNANCE.md`) | Founder + A02 | Open |
| RISK-004 | Gửi email/Zalo hàng loạt bị coi là spam (NĐ 91/2020) | Medium | High | Outreach thủ công/được duyệt (Approval Gate cứng trong A00), số lượng nhỏ, có opt-out | Founder | Open |
| RISK-005 | Chi phí Gemini/GCP vượt dự kiến | Medium | Medium | Budget alert bắt buộc trước khi chạy tải; giữ Firestore/Cloud Run/Secret Manager trong Always Free giai đoạn dev; cache kết quả | AI Architect | Open |
| RISK-006 | AI tạo nội dung audit sai/bịa | Medium | High | Bắt buộc evidence + confidence; không có PSI thì không ghi điểm; QA A09 + Founder review (`needs_review`) trước khi gửi | A09 | Mitigated (in code) |
| RISK-007 | Thiếu Git → không version control, khó rollback | — | — | Đã cài Git `2.56.1`, init repo & commit `ca37a54`, thêm `.gitignore` chống lộ secret | Founder / AI | **Closed** |
| RISK-008 | Phụ thuộc một người (Founder) cho phê duyệt → nghẽn | High | Medium | Approval Inbox gom qua `/approvals?status=pending` & Sheets mirror; ngưỡng tự động rõ ràng | A00 | Open |
| RISK-009 | **XÁC NHẬN:** 12/13 trang Elementor trên `thietkevip.com` có Mobile LCP **4,8–5,2s** (ngưỡng Poor > 4,0s) → giảm uy tín khi bán dịch vụ tối ưu tốc độ | **High (Confirmed)** | High | Đưa vào ưu tiên **P0 (`TKV-04`)**: preload ảnh/font hero, tắt lazy-load above-the-fold, tối ưu LiteSpeed Cache & defer JS (trên staging → duyệt → prod) | A07 / Founder | **Open (Confirmed)** |
| RISK-010 | Thay đổi sản phẩm Google (ADK, Gemini model) | Low | Medium | Xác minh docs đầu mỗi phase; ghi rõ phiên bản (`google-adk 2.17.1`) | AI Architect | Open |
| RISK-011 | Dữ liệu bí mật khách hàng gửi qua Gemini Developer API Free Tier có thể bị Google dùng cải thiện sản phẩm | Medium | High | Chỉ dùng Free Tier cho thử nghiệm nội bộ/dữ liệu công khai; Phase 4+ bắt buộc dùng Paid Tier hoặc Vertex AI (DEC-010) | Founder + AI | Open |
| RISK-012 | Plugin Google Drive OAuth dùng chung gặp giới hạn lưu lượng (`403 RATE_LIMIT_EXCEEDED` trên project chung) khi gọi nhiều lần liên tiếp | Medium | Low | Áp dụng exponential backoff retry; khi triển khai Cloud Run (Phase 2/3) dùng OAuth/Service Account thuộc project GCP riêng của THIETKEVIP | AI Architect | Open |
