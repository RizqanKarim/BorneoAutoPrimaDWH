# =============================================================================
# unregister_etl_task.ps1
# Menonaktifkan atau menghapus Windows Scheduled Task Borneo Auto Prima
# =============================================================================

param(
    [string]$TaskName = "BorneoAutoPrima_ETL_Railway_Weekly",
    [ValidateSet("Disable", "Unregister")]
    [string]$Action = "Disable"
)

$ErrorActionPreference = "Stop"

$Existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if (-not $Existing) {
    Write-Output "Task '$TaskName' tidak ditemukan."
    exit 0
}

if ($Action -eq "Disable") {
    Disable-ScheduledTask -TaskName $TaskName | Out-Null
    Write-Output "Task '$TaskName' berhasil dinonaktifkan."
} else {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Output "Task '$TaskName' berhasil dihapus."
}
