$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..").Path
$shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath("Desktop"))\Isla Vista - ThreeRT.lnk")
if ($shortcut.TargetPath -ne "$root\build-fast\cybrvybe_studio.exe" -or $shortcut.WorkingDirectory -ne "$root\renders\6570\growth") {throw 'shortcut mismatch'}
$log=Join-Path $shortcut.WorkingDirectory 'cybrvybe_engine.log'
$file=Join-Path $root 'out/timing-results.txt'
$probe=Start-Process -FilePath $shortcut.TargetPath -ArgumentList '--isla-status' -WindowStyle Hidden -PassThru -Wait
if ($probe.ExitCode -ne 0) {throw 'This check needs the open Isla Vista editor'}
$pattern='Shortcut request to interactive frame'
$before=@(Select-String -LiteralPath $log -SimpleMatch $pattern).Count
"Studio shortcut including process launch to frame, 5 ms polling" | Set-Content $file
foreach($trial in 1..4) {
  $timer=[Diagnostics.Stopwatch]::StartNew()
  $p=Start-Process -FilePath $shortcut.TargetPath -ArgumentList $shortcut.Arguments -WorkingDirectory $shortcut.WorkingDirectory -WindowStyle Hidden -PassThru
  do {
    Start-Sleep -Milliseconds 5
    $hits=@(Select-String -LiteralPath $log -SimpleMatch $pattern)
  } while ($hits.Count -le $before -and $timer.ElapsedMilliseconds -lt 5000)
  if ($hits.Count -le $before) { Add-Content $file "timeout";break }
  $before=$hits.Count
  Add-Content $file "$($timer.ElapsedMilliseconds) ms   $($hits[-1].Line)"
  Start-Sleep -Milliseconds 350
}
