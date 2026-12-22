# A02 – Lead Generation Agent Spec (v0.1)

Status: **Implemented (spec)** · Build: Phase 3 (B-301)

1. **ID/Tên:** A02 – Lead Generation
2. **Mục tiêu:** Tạo bản ghi công ty/lead có nguồn trong niche đã duyệt.
3. **Trách nhiệm:** tìm DN, website chính thức, kênh liên hệ **doanh nghiệp** công khai; ghi source_url + collected_at; dedup; phân loại. **Loại trừ:** không đoán ngân sách/ý định; không thu thập số/email cá nhân; không liên hệ khách.
4. **Input:** `{niche (đã duyệt – DEC-003), province?, max_results ≤ 50/run}`
5. **Output:** `companies/*`, `contacts/*` (is_personal=false), `leads/*` status `new`; publish `lead.created`.
6. **Tools:** Gemini + Search grounding; HTTP GET trang chủ/liên hệ (robots, ≤1 req/s/domain); chuẩn hoá domain.
7. **Quyền:** SA `sa-a02` – ghi companies/contacts/leads; không đọc customers/proposals.
8. **Quy tắc:** chuẩn hoá domain (bỏ www, lowercase, punycode) → doc id hash → nếu tồn tại thì chỉ cập nhật source_urls/updated_at. Email dạng cá nhân (gmail/yahoo tên người) → không lưu trừ khi là kênh DN công bố rõ (ghi legal_basis).
9. **Chất lượng:** 100% lead có source_url & collected_at; tỉ lệ trùng = 0 sau dedup.
10. **Lỗi:** site timeout → lưu company không contact, đánh dấu `contact_pending`; retry 1 lần sau 24h.
11. **Escalation:** mọi outreach → approval (MP §9).
12. **Logging:** số tìm thấy/mới/trùng/loại.
13. **Test:** MP §26 + dedup `www.ABC.vn` vs `abc.vn/`.
14. **Lịch sử:** v0.1 2026-12-22.
