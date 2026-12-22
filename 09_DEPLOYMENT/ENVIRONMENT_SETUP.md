# Environment Setup Guide (Verified 2026-12-22)

- Trạng thái: **Verified (local)** · **Pending Founder approval (GCP resources)**

## 1. Môi trường máy trạm (Windows) – Đã xác minh
| Công cụ | Phiên bản / Đường dẫn | Trạng thái |
|---|---|---|
| Git | `2.56.1.windows.2` (`C:\Program Files\Git\cmd\git.exe`) | Verified (`THIETKEVIP-AI-AGENCY/.git` đã init, commit `ca37a54`) |
| Node.js | `v26.15.0` | Verified (`services/audit-engine` 10/10 tests pass) |
| Python | `3.13.17` (`%LOCALAPPDATA%\Programs\Python\Python313\python.exe`) | Verified |
| Google Cloud CLI | `gcloud.cmd` (PowerShell chặn `gcloud.ps1` → dùng `gcloud.cmd`) | Verified (`vanhoai@gmail.com` ACTIVE, ADC tồn tại) |
| Biến môi trường `PSI_API_KEY` | Đã đặt ở User env (không in giá trị) | Verified (đo Lighthouse thật thành công) |
| Biến môi trường `GEMINI_API_KEY` | Chưa đặt | Cần thiết khi chạy reasoning LLM của ADK |
| Workspace Plugins | `gcalendar`, `gdocs`, `gdrive`, `gmail`, `gsheets`, `gslides` | Connected (`vanhoai@gmail.com`) |

## 2. Chạy local Audit Engine (A03)
```powershell
cd THIETKEVIP-AI-AGENCY\services\audit-engine
npm test
# Audit 1 trang (tự dùng $env:PSI_API_KEY nếu có)
node src/cli.js https://thietkevip.com --strategy mobile --out ../../10_REPORTS/evidence/audits
# Audit toàn bộ sitemap
node src/cli.js https://thietkevip.com --sitemap --max-pages 20 --psi-limit 15 --strategy mobile --out ../../10_REPORTS/evidence/audits
```

## 3. Chạy local Python Orchestrator (A00)
```powershell
cd THIETKEVIP-AI-AGENCY\services\orchestrator
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

## 4. Thiết lập Google Cloud (Phase 2)
Xem chi tiết kế hoạch đã kiểm chứng cú pháp trong `02_SYSTEM_ARCHITECTURE/GOOGLE_CLOUD_ARCHITECTURE.md` §3. Chỉ thực thi sau khi Founder xác nhận project mục tiêu, cho phép bật API/IAM và chốt trần ngân sách.
