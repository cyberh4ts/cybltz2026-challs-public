# The victim's side of the recording: dumpcap captures the whole run and the
# encryptor starts partway through. record.sh runs it as a scheduled task.
param([int]$CaptureSeconds, [int]$EncryptAtSeconds)
$ErrorActionPreference = 'Stop'

$adapter = (Get-NetAdapter -Physical | Select-Object -First 1).Name
# Ports 22 and 8765 are winvm's SSH and desktop agent. Their traffic crosses
# the same adapter and would give the lab away.
$cap = Start-Process 'C:\Program Files\Wireshark\dumpcap.exe' -PassThru -WindowStyle Hidden -ArgumentList (
    "-i `"$adapter`" -q -a duration:$CaptureSeconds -w C:\ProgramData\cap.pcapng " +
    '-f "not (tcp port 22 or tcp port 8765)"')
Start-Sleep $EncryptAtSeconds
Start-Process C:\Windows\Temp\encryptor.exe -WindowStyle Hidden
$cap.WaitForExit()
