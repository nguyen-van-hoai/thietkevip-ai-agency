# Google Calendar Automation (Verified 2026-12-22)

- Trạng thái: **Verified (Readonly calendar & working-hours access tested)**
- Tài khoản: `vanhoai@gmail.com` · Múi giờ xác minh: `Asia/Ho_Chi_Minh` (`dateFieldOrder: DMY`, `format24HourTime: true`).

## 1. Quy tắc vận hành (WF05 / WF06 / A10)
- Trước khi đề xuất hoặc tạo lịch họp (onboarding, review design, nghiệm thu): luôn đọc lịch ngày và kiểm tra `freebusy` để tránh trùng lịch.
- Không bao giờ tự gửi lời mời (`--send-updates all`) cho khách hàng bên ngoài khi chưa có xác nhận thời gian và danh sách người tham dự từ Founder.
- Các nhắc việc nội bộ (hạn milestone, kiểm tra bảo trì WF10) dùng lịch riêng của Founder với `--send-updates none`.

## 2. Bằng chứng kiểm thử B-207 (2026-12-22)
- `gcalendar readonly working-hours --json`: Pass (`timezone = Asia/Ho_Chi_Minh`).
- `gcalendar readonly calendars --json`: Pass (đọc thành công lịch chính `vanhoai@gmail.com` và các lịch phụ).
- Không ghi sự kiện rác vào lịch cá nhân của Founder trong bước kiểm thử.
