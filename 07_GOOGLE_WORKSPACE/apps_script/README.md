# Google Apps Script cho `THIETKEVIP_CRM_Dashboard`

Bộ script gắn trực tiếp vào Google Sheets [`THIETKEVIP_CRM_Dashboard`](https://docs.google.com/spreadsheets/d/1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw/edit?gid=661744166#gid=661744166) để Founder vận hành ngay trên bảng tính mà không cần mở terminal.

## Tính năng có sẵn
- Menu **`🚀 THIETKEVIP Agency`** ngay trên thanh công cụ Google Sheets + **Sidebar 4 Giai đoạn** (`⚡ Duyệt`, `🎨 GĐ1`, `🟢 GĐ3`, `🔧 GĐ4`).
- **Duyệt / Từ chối Gate** trực tiếp trong Sidebar (bất biến, tự lan truyền sang `Demo_Packs`, `Leads_CRM`, `Change_Requests`, tùy chọn đẩy thẳng lên Firestore `thietkevip`).
- **Quét bảo trì sống (`UrlFetchApp`)**: đo HTTP status, tốc độ (ms), kiểm tra `<form>` cho toàn bộ website trong tab `Maintenance` → `CRM_Dashboard` tự đổi đèn Xanh/Vàng/Đỏ.
- **Tạo Gmail Nháp gửi Demo (`GmailApp.createDraft`)**: chỉ tạo bản nháp, tuyệt đối không tự gửi email (tuân thủ MP §9).
- **Tạo & xử lý Yêu cầu nâng cấp GĐ4 (`Change_Requests`)**: tự tính báo giá `500.000 ₫/giờ` (hoặc `0 ₫` nếu lỗi/chỉnh sửa nhỏ ≤ 1.5h trong gói bảo trì), mở Gate 4 trên `Approval_Inbox`, bấm hoàn tất quay về GĐ3.

## Cách gắn vào Google Sheets (2 phút)
1. Mở [THIETKEVIP_CRM_Dashboard](https://docs.google.com/spreadsheets/d/1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw/edit?gid=661744166#gid=661744166) → chọn **Tiện ích mở rộng (Extensions) → Apps Script**.
2. Trong Apps Script Editor:
   - Thay toàn bộ nội dung file `Code.gs` bằng file [`Code.gs`](./Code.gs).
   - Bấm dấu `+` bên cạnh **Tệp (Files) → HTML**, đặt tên đúng là **`Sidebar`** (không cần đuôi `.html`), dán nội dung [`Sidebar.html`](./Sidebar.html).
   - Vào **Cài đặt dự án (Project Settings)** → tích chọn **"Hiển thị tệp kê khai `appsscript.json` trong trình chỉnh sửa"** → quay lại Trình chỉnh sửa, dán nội dung [`appsscript.json`](./appsscript.json).
3. Bấm **Lưu (Ctrl+S)** → quay lại tab `THIETKEVIP_CRM_Dashboard` và **tải lại (F5)** → menu **`🚀 THIETKEVIP Agency`** sẽ xuất hiện (lần đầu bấm sẽ hỏi cấp quyền Google của chính tài khoản `vanhoai@gmail.com`).
4. *(Tùy chọn — nếu muốn nút duyệt & đồng bộ đẩy thẳng lên Firestore `thietkevip`)*: trong Apps Script Editor → **Cài đặt dự án (Project Settings)** → mục **Dự án Google Cloud Platform (GCP)** → nhập Project Number **`493249363486`** (nếu chưa liên kết, mọi tính năng trên Google Sheets + Gmail Draft + Quét bảo trì sống vẫn chạy bình thường 100%).

> Lưu ý bảo mật: Script chỉ dùng quyền tối thiểu (`spreadsheets.currentonly`, `gmail.compose` chỉ tạo nháp, `datastore` cho Firestore của chính project `thietkevip`), **0 API key cứng trong mã nguồn**.
