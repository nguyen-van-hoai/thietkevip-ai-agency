# Google Drive Structure (Verified 2026-12-22)

- Trạng thái: **Verified (Live Drive workspace created)**
- Tài khoản: `vanhoai@gmail.com` · Quyền chia sẻ: **Riêng tư (chỉ Founder; không chia sẻ công khai)**
- Vai trò theo Master Plan §16: Git repo là nguồn sự thật kỹ thuật; Google Drive là không gian cộng tác và lưu tài liệu giao khách hàng.

## 1. Cấu trúc thư mục đã khởi tạo & xác minh (`gdrive readonly tree`)

```text
THIETKEVIP_AI_AGENCY/                   [ID: 1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln]
├── 01_CRM_AND_OPERATIONS/              [ID: 1qETUo0GC01lU61DUuzbdL1vkXATjLQk1]
│   └── THIETKEVIP_CRM_Dashboard        [ID: 1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw]
├── 02_AUDIT_REPORTS/                   [ID: 1n84cW6yxlw9fO4wJ4zRLt2_IN8OxeFsS]
│   └── AUDIT_thietkevip.com_2026-12-22 [ID: 1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA]
├── 03_PROPOSALS/                       [ID: 1D-OBs1Am100oyP-G0N8xARvkRM780C4t]
└── 04_CLIENT_PROJECTS/                 [ID: 1THUuergpts3Vs5WTv3B5Qcql8-r8af1o]
    └── <PRJ-ID>_<TenCongTy>/           (tạo tự động bởi WF05 khi xác nhận HĐ)
        ├── 01_Brief_and_Contract/
        ├── 02_Audit_and_Research/
        ├── 03_UX_UI_Design/
        ├── 04_Development_Staging/
        └── 05_QA_and_Handover/
```

## 2. Liên kết truy cập nhanh
- Thư mục gốc: https://drive.google.com/drive/folders/1wCAhQxs6Wf5NvRrsmcap6roTyquj43Ln
- CRM Dashboard (Sheets): https://docs.google.com/spreadsheets/d/1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw/edit
- Báo cáo Audit 13 trang `thietkevip.com` (Docs): https://docs.google.com/document/d/1uUgx6gGxmmydMG7upMr-zm1-PGHLFeeyO5jVnUL_DLA/edit

## 3. Lưu ý vận hành phát hiện khi kiểm thử
- Khi chạy qua plugin OAuth dùng chung (`project_number:1071006060591`), `drive.googleapis.com` có thể trả `403 RATE_LIMIT_EXCEEDED` tạm thời → mọi luồng tự động phải cài retry exponential backoff, và khi lên Cloud Run (Phase 2/3) cần dùng OAuth client/Service Account thuộc project GCP riêng của THIETKEVIP (`RISK-012`).
