# Weekly Report – Week 1 (2026-12-22)

- Dự án: **THIETKEVIP AI AGENCY**
- Giai đoạn: **Hoàn tất kỹ thuật Phase 1–2 + Khởi động sống Phase 3 (AI Sales Engine)**

## 1. Hoàn thành & Đã kiểm chứng (**Verified**)
1. **Business Foundation (Phase 1):** Nghiên cứu thị trường & đối thủ, ICP, gói dịch vụ & giá giả thuyết (`DEC-002..005`), quy trình sales, audit đầy đủ **13/13 trang `thietkevip.com`** kèm số đo Mobile PageSpeed Insights thật.
2. **Hạ tầng Google Cloud (`thietkevip`, `asia-southeast1`, Always Free):**
   - Bật đủ 7 APIs cốt lõi (`firestore`, `run`, `secretmanager`, `pubsub`, `artifactregistry`, `cloudbuild`, `logging`).
   - Firestore Native (`freeTier: true`, PITR tắt), 3 Pub/Sub topics, 3 Service Accounts tối thiểu quyền, Secret Manager (`psi-api-key` v1 + vỏ `gemini-api-key`), Cloud Logging (đã kiểm chứng ghi & đọc).
   - Triển khai container `tkv-orchestrator` (Python 3.13 + FastAPI + Google ADK `2.17.1` + `FirestoreStore`) lên Cloud Run (`--no-allow-unauthenticated`).
3. **Google Workspace (5/5 dịch vụ Verified):** Drive (`THIETKEVIP_AI_AGENCY` + 4 thư mục), Sheets (`THIETKEVIP_CRM_Dashboard` 3 tab), Docs (`AUDIT_thietkevip.com_2026-12-22`), Gmail (`create-draft` chỉ nháp), Calendar (`readonly`, `Asia/Ho_Chi_Minh`).
4. **Phase 3 AI Sales Engine (A02 + WF02 + A03 + Firestore ↔ Sheets Sync):**
   - 10/10 Node unit tests + 18/18 Python pytest tests pass (đủ 10 kịch bản kiểm thử MP §26).
   - Pilot chạy thật trên 3 doanh nghiệp B2B Việt Nam thuộc 3 ngành khác nhau (`cokhitantai.com`, `lithaco.vn`, `sandecks.vn`) → lưu Firestore Native + đồng bộ sống lên Google Sheets `Leads_CRM`.

## 2. Chi phí thực tế
- **0₫** (toàn bộ đang vận hành trong hạn mức Always Free — chi tiết `10_REPORTS/COST_REPORT.md`).

## 3. Rủi ro & Hành động khắc phục
- **RISK-009 (High, Confirmed):** 12/13 trang Elementor trên `thietkevip.com` có Mobile LCP **4,8–5,2s** → đưa vào ưu tiên P0 (`TKV-04`).
- **RISK-001:** Nhu cầu gói Audit trả phí chưa có xác thực sơ cấp → Founder cần gọi 5–10 doanh nghiệp tuần 1–2 theo `SALES_STRATEGY.md`.
- **Budget Alert:** Khuyến nghị Founder đặt mốc cảnh báo $1 / $5 / $10 trên Billing Account `01F438-E50047-83179D`.

## 4. Kế hoạch tuần tới
1. Xây dựng **WF04 (Sales Proposal Generator + A04)** sinh đề xuất Google Docs + email nháp + Approval Gate.
2. Founder chốt `DEC-002..005`, đặt `GEMINI_API_KEY` (nếu bật reasoning ADK) và thực hiện 5–10 cuộc gọi discovery.
3. Triển khai tối ưu Mobile LCP `TKV-04` trên staging của `thietkevip.com` (chờ quyền truy cập staging).
