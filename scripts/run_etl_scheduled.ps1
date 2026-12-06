# =============================================================================
# run_etl_scheduled.ps1
# Menjalankan ETL terjadwal ke Railway MySQL menggunakan .venv Python 3.12.6
# Default mode aman: dry-run (ubah ke apply hanya via ETL_SCHEDULE_MODE=apply)
# =============================================================================

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe   = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$LogDir      = Join-Path $ProjectRoot "logs"
$WrapperLog  = Join-Path $LogDir "task_scheduler_wrapper.log"

if (-not (Test-Path $PythonExe)) {
    throw "Python .venv tidak ditemukan di: $PythonExe"
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
}

$Timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
Add-Content -Path $WrapperLog -Value "[$Timestamp] Memulai scheduled ETL (--target railway)..."

Push-Location $ProjectRoot
try {
    & $PythonExe -m etl.scheduler_runner --target railway
    $ExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

$EndTimestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
Add-Content -Path $WrapperLog -Value "[$EndTimestamp] Selesai dengan exit code: $ExitCode"
exit $ExitCode
