# Initialize all databases from scratch (safe to re-run; tables are dropped and recreated).
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\init_project.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\init_project.ps1 -SkipData   # 不重新造业务数据

param([switch]$SkipData)

$ErrorActionPreference = "Stop"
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

# ---------- 0. dependencies ----------
Write-Host "=== 0. Dependencies ===" -ForegroundColor Cyan
foreach ($service in @("biz-data", "customer-service", "ai-service")) {
    if (-not (Test-Path (Join-Path $root "$service\.venv"))) {
        Write-Host "[fail] $service\.venv missing -> cd $service; uv sync --frozen" -ForegroundColor Red
        $failures += $service
    } else {
        Write-Host "[ok]   $service\.venv" -ForegroundColor Green
    }
}
if ($failures.Count -gt 0) { Write-Host "Install dependencies first." -ForegroundColor Red; exit 1 }

# ---------- 0.5 configuration files ----------
Write-Host ""
Write-Host "=== 0.5 Configuration files ===" -ForegroundColor Cyan
foreach ($service in @("biz-data", "customer-service", "ai-service")) {
    $envPath = Join-Path $root "$service\.env"
    if (Test-Path $envPath) {
        Write-Host "[ok]   $service\.env" -ForegroundColor Green
    } else {
        Write-Host "[fail] $service\.env missing -> copy $service\.env.example to $service\.env and fill in your values" -ForegroundColor Red
        $failures += "$service-env"
    }
}
if ($failures.Count -gt 0) {
    Write-Host ""
    Write-Host "Create the .env files first (they are git-ignored), then re-run this script." -ForegroundColor Red
    exit 1
}

# ---------- 1. locate mysql.exe ----------
Write-Host ""
Write-Host "=== 1. Locate MySQL client ===" -ForegroundColor Cyan
$mysqlExe = (Get-Command mysql.exe -ErrorAction SilentlyContinue).Source
if (-not $mysqlExe) {
    $svc = Get-CimInstance Win32_Service -Filter "Name='MySQL80'" -ErrorAction SilentlyContinue
    if ($svc -and $svc.PathName -match '^(.*)mysqld\.exe') {
        $candidate = Join-Path $Matches[1] "mysql.exe"
        if (Test-Path $candidate) { $mysqlExe = $candidate }
    }
}
if (-not $mysqlExe -or -not (Test-Path $mysqlExe)) {
    Write-Host "[fail] mysql.exe not found. Add MySQL bin to PATH or pass it manually." -ForegroundColor Red
    exit 1
}
Write-Host "[ok]   $mysqlExe" -ForegroundColor Green

# ---------- 2. PostgreSQL: create databases ----------
Write-Host ""
Write-Host "=== 2. PostgreSQL: ensure databases exist ===" -ForegroundColor Cyan
Push-Location "$root\ai-service"
try {
    uv run python -c @"
import sys
from urllib.parse import urlparse
import psycopg
from atguigu.common.settings import get_settings

url = get_settings().database_url.replace('postgresql+psycopg://', 'postgresql://').replace('postgresql+psycopg2://', 'postgresql://')
parsed = urlparse(url)
host, port = parsed.hostname, parsed.port or 5432
user, password = parsed.username, parsed.password
targets = sorted({parsed.path.lstrip('/'), 'customer_service', 'ai_customer_service'})

try:
    conn = psycopg.connect(host=host, port=port, user=user, password=password, dbname='postgres', autocommit=True)
except Exception as exc:
    print(f'  [fail] cannot connect to {host}:{port} postgres db -> {exc}')
    sys.exit(1)

try:
    for db in targets:
        exists = conn.execute('SELECT 1 FROM pg_database WHERE datname = %s', (db,)).fetchone()
        if exists:
            print(f'  [ok]   database {db} already exists')
        else:
            conn.execute(f'CREATE DATABASE \"{db}\"')
            print(f'  [new]  database {db} created')
finally:
    conn.close()
"@
    if ($LASTEXITCODE -ne 0) { $failures += "postgres-db" }
} finally { Pop-Location }

# ---------- 3. PostgreSQL: create tables ----------
Write-Host ""
Write-Host "=== 3. PostgreSQL: create tables (DROP + CREATE) ===" -ForegroundColor Cyan
foreach ($service in @("customer-service", "ai-service")) {
    Push-Location "$root\$service"
    try {
        Write-Host "  -> $service" -ForegroundColor Yellow
        uv run python -m atguigu.infrastructure.db 2>&1 | Select-Object -Last 2
        if ($LASTEXITCODE -ne 0) { $failures += "$service-tables" }
    } finally { Pop-Location }
}

# ---------- 4. MySQL: create database + tables + seed data ----------
Write-Host ""
Write-Host "=== 4. MySQL: create database, tables, data ===" -ForegroundColor Cyan
$bizEnv = Read-DotEnv "$root\biz-data\.env"
$dbHost = if ($bizEnv["DB_HOST"]) { $bizEnv["DB_HOST"] } else { "127.0.0.1" }
$dbPort = if ($bizEnv["DB_PORT"]) { $bizEnv["DB_PORT"] } else { "3306" }
$dbUser = if ($bizEnv["DB_USER"]) { $bizEnv["DB_USER"] } else { "root" }
$dbPass = $bizEnv["DB_PASSWORD"]
$dbName = if ($bizEnv["DB_NAME"]) { $bizEnv["DB_NAME"] } else { "travel" }
$sqlFile = Join-Path $root "biz-data\sql\travel.sql"

Write-Host "  create database $dbName" -ForegroundColor Yellow
& $mysqlExe --host=$dbHost --port=$dbPort --user=$dbUser --password=$dbPass `
    --execute="DROP DATABASE IF EXISTS ``$dbName``; CREATE DATABASE ``$dbName`` CHARACTER SET utf8mb4;" 2>&1 |
    Where-Object { $_ -notmatch 'Using a password' }
if ($LASTEXITCODE -ne 0) { $failures += "mysql-db" }

Write-Host "  import tables from sql\travel.sql" -ForegroundColor Yellow
cmd /c "`"$mysqlExe`" --host=$dbHost --port=$dbPort --user=$dbUser --password=$dbPass $dbName < `"$sqlFile`"" 2>&1 |
    Where-Object { $_ -notmatch 'Using a password' }
if ($LASTEXITCODE -ne 0) { $failures += "mysql-tables" }

if (-not $SkipData) {
    Push-Location "$root\biz-data"
    try {
        Write-Host "  generate business data (profile: smoke)" -ForegroundColor Yellow
        $env:PYTHONIOENCODING = "utf-8"
        uv run -m generate.main --profile smoke 2>&1 | Select-Object -Last 3
        if ($LASTEXITCODE -ne 0) { $failures += "mysql-data" }
    } finally { Pop-Location }
}

# ---------- 5. knowledge base (needs ai-service running) ----------
Write-Host ""
Write-Host "=== 5. Knowledge base ===" -ForegroundColor Cyan
Write-Host "  Knowledge is uploaded over HTTP, so start the services first, then run:" -ForegroundColor Yellow
Write-Host "    cd knowledge" -ForegroundColor Yellow
Write-Host "    uv run --no-project --with pyjwt python upload_knowledge.py" -ForegroundColor Yellow

# ---------- summary ----------
Write-Host ""
if ($failures.Count -eq 0) {
    Write-Host "Database initialization finished." -ForegroundColor Green
    Write-Host "Next: scripts\start_all.ps1 -WithFrontend" -ForegroundColor Green
    exit 0
} else {
    Write-Host "Failed steps: $($failures -join ', ')" -ForegroundColor Red
    exit 1
}
