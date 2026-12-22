# Risk Register

| ID | Risk | Probability | Impact | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| RISK-001 | Nhu cầu "redesign/audit" có thể thấp hơn nhu cầu "làm web mới giá rẻ" tại VN | Medium | High | Customer discovery 5–10 cuộc gọi trong tuần 1–2; A/B landing Audit | Founder | Open |
| RISK-002 | Cạnh tranh giá với agency lớn (Mona, Bizfly) và freelancer giá rẻ | High | Medium | Định vị evidence-based audit + niche B2B; không đua giá | Founder | Open |
| RISK-003 | Thu thập dữ liệu lead vi phạm Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân | Medium | High | Chỉ lưu dữ liệu doanh nghiệp công khai; không lưu cá nhân khi không cần; data retention; outreach cần duyệt | Founder + A02 | Open |
| RISK-004 | Gửi email/Zalo hàng loạt bị coi là spam (NĐ 91/2020) | Medium | High | Outreach thủ công/được duyệt, số lượng nhỏ, có opt-out | Founder | Open |
| RISK-005 | Chi phí Gemini/GCP vượt dự kiến | Medium | Medium | Budget alert, quota, chọn model theo độ khó, cache | AI Architect | Open |
| RISK-006 | AI tạo nội dung audit sai/bịa | Medium | High | Bắt buộc evidence + confidence; QA A09 + Founder review trước khi gửi | A09 | Open |
| RISK-007 | Thiếu Git → không version control, khó rollback | High (hiện tại) | Medium | Founder cài Git (BLK-01) | Founder | Open |
| RISK-008 | Phụ thuộc một người (Founder) cho phê duyệt → nghẽn | High | Medium | Approval inbox gom theo ngày; ngưỡng tự động rõ ràng | A00 | Open |
| RISK-009 | Site hiện tại (Elementor + Astra, 24 script) có thể chậm trên mobile làm giảm uy tín khi bán dịch vụ tốc độ | Medium | Medium | Đo PSI khi có key; tối ưu trong backlog TKV-xx | A07 | Open |
| RISK-010 | Thay đổi sản phẩm Google (ADK, Antigravity) | Low | Medium | Xác minh docs đầu mỗi phase, ghi ngày nguồn | AI Architect | Open |
