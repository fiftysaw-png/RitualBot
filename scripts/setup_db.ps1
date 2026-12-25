# Create database for the bot (local PostgreSQL, no Docker)
# Run: .\scripts\setup_db.ps1

$psql = "C:\Program Files\PostgreSQL\17\bin\psql.exe"
$sqlFile = Join-Path $PSScriptRoot "init_db.sql"

if (-not (Test-Path $psql)) {
    Write-Host "PostgreSQL not found. Install from https://www.postgresql.org/download/windows/" -ForegroundColor Red
    exit 1
}

Write-Host "Enter postgres user password (set during PostgreSQL install):" -ForegroundColor Yellow
& $psql -U postgres -h localhost -f $sqlFile

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "Done. Use in .env:" -ForegroundColor Green
    Write-Host "DATABASE_URL=postgresql+asyncpg://ritual:ritual@localhost:5432/ritual_bot"
}
else {
    Write-Host ""
    Write-Host "If user/database already exist, try: python main.py" -ForegroundColor Yellow
}
