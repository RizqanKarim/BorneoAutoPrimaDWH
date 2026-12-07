# =============================================================================
# register_etl_task.ps1
# Mendaftarkan Windows Task Scheduler untuk ETL Mingguan Borneo Auto Prima
# Jadwal: Setiap hari Senin pukul 02:00 (zona waktu Windows: Banjarmasin / WITA)
# CATATAN: Jalankan manual oleh administrator/pengguna setelah peninjauan.
# =============================================================================

param(
    [string]$TaskName = "BorneoAutoPrima_ETL_Railway_Weekly",
    [string]$AtTime   = "02:00"
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ScriptPath  = Join-Path $ProjectRoot "scripts\run_etl_scheduled.ps1"

if (-not (Test-Path $ScriptPath)) {
    throw "Script target tidak ditemukan: $ScriptPath"
}

$Action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$ScriptPath`"" `
    -WorkingDirectory $ProjectRoot

$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At $AtTime

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -DontStopIfGoingOnBatteries `
    -AllowStartIfOnBatteries `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "ETL Mingguan Borneo Auto Prima DWH ke Railway MySQL (Senin 02:00 WITA)" `
    -Force

Write-Output "Task '$TaskName' berhasil didaftarkan (Senin pukul $AtTime)."
