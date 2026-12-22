# End-to-End Customer Project Simulation Report

- Ngày thực hiện: **2026-12-22**
- Project ID: **`PRJ-SIM-9a85e38be5`** (`is_simulation: true` — gắn nhãn `[SIMULATION]` xuyên suốt để tuyệt đối không làm sai lệch doanh thu thật `0 ₫`)
- Đối tượng mô phỏng dựa trên dữ liệu audit thật: **Công ty TNHH SX-TM-DV Kỹ thuật Cơ khí Tấn Tài** (`cokhitantai.com`, ngành `san_xuat_b2b`)
- Kết quả chung: **PASS (7/7 milestones, đủ 10 workflows WF01–WF10, chạy trên Firestore Native + Google Workspace + Cloud Run `v0.5.0`)**

## 1. Chuỗi thực thi đầy đủ từ đầu tới cuối (13 bước Master Plan §4)

| Giai đoạn | Workflow / Agent | Kết quả thực tế | Bằng chứng sống |
|---|---|---|---|
| 1. Sourcing & Qualification | WF01 + WF02 (`A02`) | Thu thập công khai có `source_url`, chuẩn hóa domain, lọc Nghị định 13, chấm điểm 55 (Hạng C) | Firestore `leads/lead_f52e0a54e1345568a4f3` + Sheets `Leads_CRM` |
| 2. Technical Audit | WF03 (`A03`) | Đo thật Mobile PSI: Performance 63, Accessibility 72, **CLS = 0,798 (Poor)**, **thiếu `<meta viewport>` (High)**, 0 H1, 25/45 ảnh thiếu `alt` | `10_REPORTS/evidence/audits/cokhitantai.com_home_mobile_2026-12-22.md` |
| 3. QA Audit Gate | `A09` | Duyệt độc lập báo cáo `3a5c61422a215866` (`status = approved`) | Firestore `audit_reports/3a5c61422a215866` |
| 4. Sales Proposal & Gate | WF04 (`A04`) | Sinh `PROP-34bc41225e04` (`RDS-1` – 15.000.000 ₫ + đủ 10 ranh giới MP §3.2) + Docs + Gmail draft + khóa `APR-34bc41225e04` | Docs `15UOVYC0HMOooAKQhmhLIAm4ItJa8gGD65PXUTrRg5_I` · Draft `r-4842552334680251895` |
| 5. Customer Onboarding | WF05 (`A10`) | Tạo `CUST-SIM-9a85e38be5`, `PRJ-SIM-9a85e38be5`, 7 milestones, cây Drive 5 cấp (tự phục hồi chống trùng khi gặp Drive rate-limit `RISK-012`), Brief Doc + Onboarding Gmail draft | Drive `1IWLlpBwgAbCe0ysXkS1vIiLHJKcWpzvB` · Brief Doc `1E7ZIz7GhaYKO672MR1epZ0aEpWlDKkbv974G3r3kwrM` · Draft `r2023341271400151733` |
| 6. Project Management | WF06 (`A10`/`A00`) | Chốt Brief (`M1`) + kiểm thử Change Request tạo Approval Gate `scope_change` (Founder quyết định `rejected` ghi bất biến) | Firestore `projects/PRJ-SIM-9a85e38be5` & `approvals/` |
| 7. UX/UI Production | WF07 (`A05`/`A06`) | Sinh Sitemap, User Flow, Design Tokens khắc phục viewport & CLS + xuất UX/UI Spec Doc + Design Freeze (`M2`, `M3`) | UX/UI Doc `1HbYU6j4mAjmkmKSI6WLjhvoy-aalOTWy8nd3tsDtfsE` |
| 8. WordPress Staging | WF08 (`A07`) | Tạo Staging Build manifest (`v1.0-staging`, theme `astra-child-tkv`, 18 redirect 301) + bộ hardening `06_WEBSITE_PRODUCTION/wp-starter-theme/` (`M4`) | `06_WEBSITE_PRODUCTION/wp-starter-theme/` |
| 9. Independent QA + Retest | WF09 (`A09`) | Vòng 1 (`QA-01-e38be5`): bắt lỗi High `DEF-SIM-001` → **`fail`** trả về `dev`. Vòng 2 (`QA-02-e38be5` trên `v1.1-staging`): xác nhận fix → **`pass`** (`M5`), tự động khóa **Approval Gate `prod_deploy`** (`APR-73ae78abe537`) | Firestore `projects/PRJ-SIM-9a85e38be5` & `approvals/APR-73ae78abe537` |
| 10. Authorized Handover | WF09 (`Founder`/`A10`) | Founder duyệt `APR-73ae78abe537` → bàn giao (`M6`, `M7`), xuất Handover Doc vào `05_QA_and_Handover/`, chuyển trạng thái `maintenance` | Handover Doc `1wdk-gY092M-ZzfRXjdz1yO76FzdnNsSnHeo09KclgKk` |
| 11. Live Maintenance | WF10 (`A10`) | Kiểm tra sống HTTP + hạn chứng chỉ TLS SSL + `<form>`: `thietkevip.com` (**HTTP 200, 91 ms, SSL còn 56 ngày, form OK**), `cokhitantai.com` (**HTTP 200, 710 ms, SSL còn 37 ngày, form OK**) | Firestore `maintenance_checks/MNT-e4d69cb75f2d`, `MNT-bde34f272e77` |

## 2. Hạn chế được công bố minh bạch
- Giai đoạn WF08/WF09 trong mô phỏng chưa triển khai lên một máy chủ WordPress staging thực tế của khách hàng (chưa có hosting staging khách hàng); bộ starter hardening (`functions.php`, `theme.json`) và luồng kiểm soát cổng (gate) đã sẵn sàng để gắn vào staging thật khi ký dự án đầu tiên.
- Không có email thật nào được gửi tới `cokhitantai.com`; toàn bộ email chỉ dừng ở trạng thái **Draft** trên hộp thư của Founder.
