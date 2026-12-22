# Google Sheets CRM & Operations Dashboard (Verified 2026-12-22)

- Trạng thái: **Verified (Live spreadsheet created, formatted & readback-tested)**
- Spreadsheet ID: `1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw`
- URL: https://docs.google.com/spreadsheets/d/1je6IHnzXD0Yuqs1_zW2H99x1DgDgq4LTUOAirRkPsDw/edit
- Thư mục Drive: `THIETKEVIP_AI_AGENCY/01_CRM_AND_OPERATIONS/`
- Múi giờ: `Asia/Ho_Chi_Minh`

## Các tab đã cấu hình (khớp `05_DATA_AND_CRM/CRM_FIELDS.md`)
| Tab | Sheet ID | Hàng tiêu đề | Dữ liệu ban đầu |
|---|---|---|---|
| `Leads_CRM` | `0` | `A1:M1` (13 cột, bôi đậm, đóng băng hàng 1) | 1 dòng tự audit nội bộ `[INTERNAL/SELF-AUDIT] thietkevip.com` gắn link báo cáo Docs thật (không có dữ liệu mẫu giả lập) |
| `Projects_Tracker` | `1477698199` | `A1:K1` (11 cột, bôi đậm, đóng băng hàng 1) | 1 dòng theo dõi nội bộ `PRJ-000-INTERNAL` |
| `Approval_Inbox` | `954203666` | `A1:G1` (7 cột, bôi đậm, đóng băng hàng 1) | 4 yêu cầu chờ Founder duyệt thực tế: `BLK-GCP-01`, `BLK-GCP-02`, `DEC-002..005`, `BLK-KEY-01` |

## Nguyên tắc đồng bộ
- Khi Firestore hoạt động (Phase 2/3), Firestore là **Source of Truth**; Sheets đóng vai trò Operational View được đồng bộ định kỳ/theo sự kiện.
- Không hiển thị số liệu kinh doanh giả lập dưới dạng số liệu thật (MP §28).
