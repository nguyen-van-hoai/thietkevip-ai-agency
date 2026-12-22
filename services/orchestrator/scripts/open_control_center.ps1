# Launch private IAM-authenticated proxy to THIETKEVIP Founder Control Center on Cloud Run.
# Usage: powershell -ExecutionPolicy Bypass -File .\scripts\open_control_center.ps1
param([int]$Port = 8080)
Write-Host "Starting authenticated Cloud Run proxy for tkv-orchestrator on http://127.0.0.1:$Port ..." -ForegroundColor Cyan
Write-Host "Open http://127.0.0.1:$Port in your browser. Press Ctrl+C to stop." -ForegroundColor Green
Start-Process "http://127.0.0.1:$Port"
gcloud.cmd run services proxy tkv-orchestrator --region=asia-southeast1 --project=thietkevip --port=$Port
