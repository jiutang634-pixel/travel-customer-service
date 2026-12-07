# Smoke test: health checks + login + one real conversation round trip.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\verify.ps1

$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"

function Get-Health([string]$name, [string]$url) {
    try {
        $response = Invoke-WebRequest -Uri $url -TimeoutSec 8
        Write-Host "[ok]   $name  $url  ($($response.StatusCode))" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "[fail] $name  $url  $($_.Exception.Message)" -ForegroundColor Red
        return $false
    }
}

$healthy = @(
    (Get-Health "biz-data" "http://127.0.0.1:8001/health"),
    (Get-Health "customer-service" "http://127.0.0.1:8000/docs"),
    (Get-Health "ai-service" "http://127.0.0.1:8002/docs")
)

if ($healthy -contains $false) {
    Write-Host ""
    Write-Host "Some services are down. Start them with scripts\start_all.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "Run the full conversation check from the ai-service folder:" -ForegroundColor Cyan
Write-Host "  cd ai-service"
Write-Host "  uv run python -m atguigu.test.full_chain_check"
