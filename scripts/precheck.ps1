# Pre-flight check before starting the demo.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\precheck.ps1

$root = Split-Path -Parent $PSScriptRoot
$failures = @()

Write-Host "=== 1. Virtual machine (PostgreSQL 5432 / Redis 6379) ===" -ForegroundColor Cyan
$pgUp = Test-NetConnection 192.168.10.100 -Port 5432 -InformationLevel Quiet -WarningAction SilentlyContinue
$redisUp = Test-NetConnection 192.168.10.100 -Port 6379 -InformationLevel Quiet -WarningAction SilentlyContinue
if ($pgUp) { Write-Host "[ok]   PostgreSQL 192.168.10.100:5432" -ForegroundColor Green }
else { Write-Host "[fail] PostgreSQL 192.168.10.100:5432  -> start VMware VM D:\ecommerce-cs\ecommerce-cs.vmx" -ForegroundColor Red; $failures += "postgres" }
if ($redisUp) { Write-Host "[ok]   Redis 192.168.10.100:6379" -ForegroundColor Green }
else { Write-Host "[fail] Redis 192.168.10.100:6379  -> start the same VM" -ForegroundColor Red; $failures += "redis" }

Write-Host ""
Write-Host "=== 2. Local MySQL 3306 ===" -ForegroundColor Cyan
$mysqlListener = Get-NetTCPConnection -LocalPort 3306 -State Listen -ErrorAction SilentlyContinue
if ($mysqlListener) {
    Write-Host "[ok]   MySQL is listening on 3306 (pid $($mysqlListener | Select-Object -First 1 | ForEach-Object { $_.OwningProcess }))" -ForegroundColor Green
} else {
    Write-Host "[fail] MySQL is not listening on 3306  -> start service MySQL80" -ForegroundColor Red
    $failures += "mysql"
}

Write-Host ""
Write-Host "=== 3. Dependencies ===" -ForegroundColor Cyan
foreach ($service in @("biz-data", "customer-service", "ai-service")) {
    $venv = Join-Path $root "$service\.venv"
    if (Test-Path $venv) { Write-Host "[ok]   $service\.venv" -ForegroundColor Green }
    else { Write-Host "[fail] $service\.venv  -> cd $service; uv sync" -ForegroundColor Red; $failures += $service }
}
foreach ($frontend in @("user-frontend", "admin-frontend")) {
    $modules = Join-Path $root "frontend\$frontend\node_modules"
    if (Test-Path $modules) { Write-Host "[ok]   $frontend\node_modules" -ForegroundColor Green }
    else { Write-Host "[fail] $frontend\node_modules  -> cd frontend\$frontend; npm install" -ForegroundColor Red; $failures += $frontend }
}

Write-Host ""
if ($failures.Count -eq 0) {
    Write-Host "All checks passed. You can start: scripts\start_all.ps1 -WithFrontend" -ForegroundColor Green
    exit 0
} else {
    Write-Host "Failed checks: $($failures -join ', ')" -ForegroundColor Red
    exit 1
}
