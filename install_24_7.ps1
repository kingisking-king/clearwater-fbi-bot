# Starts the FBI bot every time you log in to Windows and restarts it if it crashes.
# Run once:  powershell -ExecutionPolicy Bypass -File install_24_7.ps1
# Undo:      Unregister-ScheduledTask -TaskName "FBI Discord Bot" -Confirm:$false
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$dir\run_bot.bat`"" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "FBI Discord Bot" -Action $action -Trigger $trigger -Settings $settings -Description "Runs the Clearwater FBI Discord bot" -Force | Out-Null
Write-Host "Installed. The bot starts every time you log in. Starting it now..."
Start-ScheduledTask -TaskName "FBI Discord Bot"
