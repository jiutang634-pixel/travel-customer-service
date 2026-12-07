# Start all services of the travel customer-service demo, each in its own window.
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1 -WithFrontend

param([switch]$WithFrontend)

$root = Split-Path -Parent $PSScriptRoot

$services = @(
    @{ Name = "biz-data";         Dir = Join-Path $root "biz-data";         Module = "app.main";     Port = 8001 },
    @{ Name = "customer-service"; Dir = Join-Path $root "customer-service"; Module = "atguigu.main"; Port = 8000 },
    @{ Name = "ai-service";       Dir = Join-Path $root "ai-service";       Module = "atguigu.main"; Port = 8002 }
)

foreach ($service in $services) {
    $busy = Get-NetTCPConnection -LocalPort $service.Port -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        Write-Host "[skip] $($service.Name) port $($service.Port) is already in use." -ForegroundColor Yellow
        continue
    }

    $command = "`$host.UI.RawUI.WindowTitle='$($service.Name) :$($service.Port)'; Set-Location '$($service.Dir)'; `$env:PYTHONIOENCODING='utf-8'; uv run -m $($service.Module)"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $command
    Write-Host "[start] $($service.Name) -> http://127.0.0.1:$($service.Port)" -ForegroundColor Green
    Start-Sleep -Seconds 2
}

if ($WithFrontend) {
    $frontends = @(
        @{ Name = "user-frontend";  Dir = Join-Path $root "frontend\user-frontend";  Port = 5173 },
        @{ Name = "admin-frontend"; Dir = Join-Path $root "frontend\admin-frontend"; Port = 5174 }
    )
    foreach ($frontend in $frontends) {
        if (-not (Test-Path (Join-Path $frontend.Dir "node_modules"))) {
            Write-Host "[warn] $($frontend.Name) 缺少 node_modules，请先在该目录执行 npm install" -ForegroundColor Yellow
            continue
        }
        $busy = Get-NetTCPConnection -LocalPort $frontend.Port -State Listen -ErrorAction SilentlyContinue
        if ($busy) {
            Write-Host "[skip] $($frontend.Name) port $($frontend.Port) is already in use." -ForegroundColor Yellow
            continue
        }
        $command = "`$host.UI.RawUI.WindowTitle='$($frontend.Name) :$($frontend.Port)'; Set-Location '$($frontend.Dir)'; npm run dev"
        Start-Process powershell -ArgumentList "-NoExit", "-Command", $command
        Write-Host "[start] $($frontend.Name) -> http://127.0.0.1:$($frontend.Port)" -ForegroundColor Green
        Start-Sleep -Seconds 2
    }
}

Write-Host ""
Write-Host "Wait about 15 seconds, then run: powershell -ExecutionPolicy Bypass -File scripts\verify.ps1"
