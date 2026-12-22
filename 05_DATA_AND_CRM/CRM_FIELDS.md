# CRM Fields Mapping (Firestore ↔ Google Sheets View)

- Trạng thái: **Implemented (design)** · Cập nhật: 2026-12-22
- Nguyên tắc: **Firestore là nguồn sự thật (Source of Truth)**; Google Sheets chỉ là giao diện xem/lọc vận hành cho Founder (MP §6).

## 1. Bảng `Leads_CRM` (Sheet tab 1)
| Cột Sheet | Trường Firestore | Kiểu | Chỉnh sửa tay? | Ghi chú |
|---|---|---|---|---|
| `lead_id` | `leads.id` | string | Không | Khóa chính `lead_{company_id}` |
| `company_name` | `companies.legal_name` | string | Có (sync ngược có kiểm tra) | Tên pháp lý công ty |
| `domain` | `companies.domain` | string | Không | Đã chuẩn hóa (bỏ `www.`) |
| `niche` | `leads.niche` | enum | Có | `xay_dung`, `dien_mat_troi`, `san_xuat_b2b`, `khac` |
| `province` | `companies.province` | string | Có | Tỉnh/thành |
| `business_contact` | `contacts.value` (chính) | string | Có | Chỉ kênh DN công khai (`is_personal=false`) |
| `score` | `leads.score` | int (0–100) | Không | Tín hiệu ưu tiên nội bộ, không phải ngân sách |
| `class` | `leads.class` | A/B/C/D | Không | A≥80, B 60–79, C 40–59, D<40 |
| `status` | `leads.status` | enum | Có | `new → qualified → contacted → call_booked → audit_sold → proposal → won/lost` |
| `latest_audit_url` | `audit_reports.report_doc_url` | URL | Không | Link báo cáo audit |
| `source_url` | `companies.source_urls[0]` | URL | Không | Bắt buộc có nguồn |
| `collected_at` | `companies.collected_at` | ISO date | Không | Ngày thu thập |
| `next_action` | `leads.next_action` | string | Có | Hành động kế tiếp |

## 2. Bảng `Projects_Tracker` (Sheet tab 2)
`project_id`, `customer_name`, `package_code`, `stage`, `price_vnd`, `start_date`, `due_date`, `design_approved`, `qa_status`, `drive_folder_url`, `next_milestone`.

## 3. Bảng `Approval_Inbox` (Sheet tab 3 – mirror của `approvals/` pending)
`approval_id`, `action_type`, `target_ref`, `impact`, `requested_by`, `created_at`, `status`.
