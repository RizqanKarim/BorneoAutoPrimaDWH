# =============================================================================
# run_backup_scheduled.ps1
# Menjalankan backup harian/mingguan Railway MySQL menggunakan .venv Python 3.12.6
# Default mode aman: dry-run (tambahkan -Apply hanya setelah siap produksi)
# =============================================================================

param(
    [ValidateSet("daily", "weekly")]
    [string]$Tier = "daily",
    [switch]$Apply
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe   = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$LogDir      = Join-Path $ProjectRoot "logs"
$WrapperLog  = Join-Path $LogDir "backup_wrapper.log"

if (-not (Test-Path $PythonExe)) {
    throw "Python .venv tidak ditemukan di: $PythonExe"
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
}

$ModeArg = if ($Apply) { "--apply" } else { "--dry-run" }
$Timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
Add-Content -Path $WrapperLog -Value "[$Timestamp] Memulai backup Railway (tier=$Tier, mode=$ModeArg)..."

Push-Location $ProjectRoot
try {
    & $PythonExe -m etl.backup_railway --tier $Tier $ModeArg
    $ExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

$EndTimestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
Add-Content -Path $WrapperLog -Value "[$EndTimestamp] Backup selesai dengan exit code: $ExitCode"
exit $ExitCode
