# Pre-flight check before starting the demo.
# Reads connection targets from each service's .env, so it works on any machine.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\precheck.ps1

$root = Split-Path -Parent $PSScriptRoot
$failures = @()

function Read-DotEnv([string]$path) {
    $map = @{}
    if (-not (Test-Path $path)) { return $map }
    # Force UTF8: .env contains Chinese comments, and default ANSI decoding swallows following newlines
    Get-Content $path -Encoding UTF8 | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
            $map[$Matches[1]] = $Matches[2].Trim()
        }
    }
    return $map
}

function Get-HostPort([string]$url, [int]$defaultPort) {
    if (-not $url) { return $null }
    $normalized = $url -replace '^[a-z0-9\+\-]+://', 'http://'
    try {
        $uri = [System.Uri]$normalized
        $port = if ($uri.Port -gt 0) { $uri.Port } else { $defaultPort }
        return [pscustomobject]@{ Host = $uri.Host; Port = $port }
    } catch { return $null }
}

Write-Host "=== 0. Configuration files ===" -ForegroundColor Cyan
$requiredEnv = @{
    "biz-data\.env"          = "$root\biz-data\.env"
    "customer-service\.env"  = "$root\customer-service\.env"
    "ai-service\.env"        = "$root\ai-service\.env"
}
foreach ($label in $requiredEnv.Keys) {
    if (Test-Path $requiredEnv[$label]) {
        Write-Host "[ok]   $label" -ForegroundColor Green
    } else {
        $example = $requiredEnv[$label] -replace '\.env$', '.env.example'
        Write-Host "[fail] $label missing  -> copy $example to .env and fill in your values" -ForegroundColor Red
        $failures += "env:$label"
    }
}

$custEnv = Read-DotEnv "$root\customer-service\.env"
$bizEnv = Read-DotEnv "$root\biz-data\.env"

Write-Host ""
Write-Host "=== 1. PostgreSQL and Redis (targets from customer-service\.env) ===" -ForegroundColor Cyan
$pgUrl = $custEnv["DATABASE_URL"]
$redisUrl = $custEnv["REDIS_URL"]

if ($pgUrl) {
    $pg = Get-HostPort $pgUrl 5432
    if ($pg) {
        $up = Test-NetConnection $pg.Host -Port $pg.Port -InformationLevel Quiet -WarningAction SilentlyContinue
        if ($up) { Write-Host "[ok]   PostgreSQL $($pg.Host):$($pg.Port)" -ForegroundColor Green }
        else { Write-Host "[fail] PostgreSQL $($pg.Host):$($pg.Port) unreachable -> start your PostgreSQL server" -ForegroundColor Red; $failures += "postgres" }
    }
} else {
    Write-Host "[skip] DATABASE_URL not configured in customer-service\.env" -ForegroundColor Yellow
}

if ($redisUrl) {
    $redis = Get-HostPort $redisUrl 6379
    if ($redis) {
        $up = Test-NetConnection $redis.Host -Port $redis.Port -InformationLevel Quiet -WarningAction SilentlyContinue
        if ($up) { Write-Host "[ok]   Redis $($redis.Host):$($redis.Port)" -ForegroundColor Green }
        else { Write-Host "[fail] Redis $($redis.Host):$($redis.Port) unreachable -> start your Redis server" -ForegroundColor Red; $failures += "redis" }
    }
} else {
    Write-Host "[skip] REDIS_URL not configured in customer-service\.env" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== 2. MySQL (targets from biz-data\.env) ===" -ForegroundColor Cyan
$dbHost = if ($bizEnv["DB_HOST"]) { $bizEnv["DB_HOST"] } else { "127.0.0.1" }
$dbPort = if ($bizEnv["DB_PORT"]) { [int]$bizEnv["DB_PORT"] } else { 3306 }
$mysqlUp = Test-NetConnection $dbHost -Port $dbPort -InformationLevel Quiet -WarningAction SilentlyContinue
if ($mysqlUp) { Write-Host "[ok]   MySQL $dbHost`:$dbPort" -ForegroundColor Green }
else { Write-Host "[fail] MySQL $dbHost`:$dbPort unreachable -> start MySQL service" -ForegroundColor Red; $failures += "mysql" }

Write-Host ""
Write-Host "=== 3. Dependencies ===" -ForegroundColor Cyan
foreach ($service in @("biz-data", "customer-service", "ai-service")) {
    $venv = Join-Path $root "$service\.venv"
    if (Test-Path $venv) { Write-Host "[ok]   $service\.venv" -ForegroundColor Green }
    else { Write-Host "[fail] $service\.venv  -> cd $service; uv sync --frozen" -ForegroundColor Red; $failures += $service }
}
foreach ($frontend in @("user-frontend", "admin-frontend")) {
    $modules = Join-Path $root "frontend\$frontend\node_modules"
    if (Test-Path $modules) { Write-Host "[ok]   $frontend\node_modules" -ForegroundColor Green }
    else { Write-Host "[fail] $frontend\node_modules  -> cd frontend\$frontend; npm ci" -ForegroundColor Red; $failures += $frontend }
}

Write-Host ""
if ($failures.Count -eq 0) {
    Write-Host "All checks passed. You can start: scripts\start_all.ps1 -WithFrontend" -ForegroundColor Green
    exit 0
} else {
    Write-Host "Failed checks: $($failures -join ', ')" -ForegroundColor Red
    exit 1
}
