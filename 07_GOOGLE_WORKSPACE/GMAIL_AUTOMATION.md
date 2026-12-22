# Gmail Automation & Draft-First Policy (Verified 2026-12-22)

- Trạng thái: **Verified (Readonly + Draft creation tested; Outbound Send intentionally NOT executed)**
- Tài khoản: `vanhoai@gmail.com`

## 1. Chính sách an toàn bắt buộc (MP §9)
- Agent (A02, A04, A10) **CHỈ tạo bản nháp (`create-draft`)**, tuyệt đối không tự gọi `send` / `send-draft` cho khách hàng hay prospect khi chưa có phê duyệt tường minh của Founder (`approvals.status = approved`).
- Không gửi chiến dịch hàng loạt không kiểm soát (tuân thủ Nghị định 91/2020/NĐ-CP).

## 2. Bằng chứng kiểm thử B-207 (2026-12-22)
- `gmail readonly drafts --max 3 --json`: Pass (đọc danh sách nháp hiện hữu).
- `gmail mutate create-draft --to "vanhoai@gmail.com" --md --body-file ...`: Pass → tạo nháp `ID=r-6077777170020629737` (chưa gửi, nằm trong hộp Thư nháp để Founder xem trực tiếp).
