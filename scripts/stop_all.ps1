# Stop all services of the travel customer-service demo.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\stop_all.ps1
#        powershell -ExecutionPolicy Bypass -File scripts\stop_all.ps1 -BackendOnly

param([switch]$BackendOnly)

$ports = if ($BackendOnly) { @(8000, 8001, 8002) } else { @(8000, 8001, 8002, 5173, 5174) }

foreach ($port in $ports) {
    $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if (-not $connections) {
        Write-Host "[free] port $port has no listener."
        continue
    }
    foreach ($connection in $connections) {
        try {
            Stop-Process -Id $connection.OwningProcess -Force
            Write-Host "[stop] port $port pid $($connection.OwningProcess)" -ForegroundColor Green
        }
        catch {
            Write-Host "[fail] port $port pid $($connection.OwningProcess): $($_.Exception.Message)" -ForegroundColor Red
        }
    }
}

Write-Host ""
Write-Host "Start again with: scripts\start_all.ps1 -WithFrontend"
