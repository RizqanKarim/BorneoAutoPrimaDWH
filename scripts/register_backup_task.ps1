[CmdletBinding()]
param(
    [string]$DailyAt = "04:00",
    [string]$WeeklyAt = "06:00",
    [string]$WeeklyDay = "Sunday",
    [switch]$Apply
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackupRunner = Join-Path $ProjectRoot "scripts\run_backup_scheduled.ps1"
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$CaFile = Join-Path $ProjectRoot "dashboard\certs\railway-ca.pem"
$LoginFile = Join-Path $env:APPDATA "MySQL\.mylogin.cnf"

# Validasi zona waktu komputer: WITA (UTC+08).
if ((Get-TimeZone).BaseUtcOffset -ne [TimeSpan]::FromHours(8)) {
    throw "Zona waktu Windows harus UTC+08 untuk jadwal WITA."
}

# Validasi file dan kredensial yang diperlukan.
foreach ($path in @($BackupRunner, $PythonExe, $CaFile, $LoginFile)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Persyaratan tidak ditemukan: $path"
    }
}

$TaskDaily = "BorneoAutoPrima_Backup_Railway_Daily"
$TaskWeekly = "BorneoAutoPrima_Backup_Railway_Weekly"

$ModeLabel = if ($Apply) { "APPLY" } else { "DRY-RUN" }

# Akun Windows yang sama dengan pemilik MySQL Login Path.
$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

$Principal = New-ScheduledTaskPrincipal `
    -UserId $CurrentUser `
    -LogonType Interactive `
    -RunLevel Limited

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -DontStopIfGoingOnBatteries `
    -AllowStartIfOnBatteries `
    -MultipleInstances IgnoreNew

$DailyArgs = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$BackupRunner`" -Tier daily"
$WeeklyArgs = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$BackupRunner`" -Tier weekly"

# Default tanpa -Apply adalah dry-run.
if ($Apply) {
    $DailyArgs += " -Apply"
    $WeeklyArgs += " -Apply"
}

$DailyAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument $DailyArgs `
    -WorkingDirectory $ProjectRoot

$WeeklyAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument $WeeklyArgs `
    -WorkingDirectory $ProjectRoot

$DailyTrigger = New-ScheduledTaskTrigger -Daily -At $DailyAt

$WeeklyTrigger = New-ScheduledTaskTrigger `
    -Weekly `
    -DaysOfWeek $WeeklyDay `
    -At $WeeklyAt

# Daftarkan atau perbarui hanya dua task backup milik proyek ini.
Register-ScheduledTask `
    -TaskName $TaskDaily `
    -Action $DailyAction `
    -Trigger $DailyTrigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Backup harian Railway Borneo Auto Prima, WITA, mode $ModeLabel" `
    -Force | Out-Null

Register-ScheduledTask `
    -TaskName $TaskWeekly `
    -Action $WeeklyAction `
    -Trigger $WeeklyTrigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Backup mingguan Railway Borneo Auto Prima, WITA, mode $ModeLabel" `
    -Force | Out-Null

Write-Host "[SUCCESS] Kedua task backup berhasil didaftarkan."
Write-Host "Daily  : $DailyAt WITA"
Write-Host "Weekly : $WeeklyDay $WeeklyAt WITA"
Write-Host "Mode   : $ModeLabel"
Write-Host "User   : $CurrentUser"
