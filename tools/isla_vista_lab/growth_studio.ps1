$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path "$PSScriptRoot/../../../build-fast/cybrvybe_studio.exe").Path
Push-Location (Resolve-Path "$PSScriptRoot/../../../renders/6570/growth")
try {
    $probe=Start-Process -FilePath $exe -ArgumentList '--isla-status' -Wait -PassThru -WindowStyle Hidden
    if ($probe.ExitCode -eq 0) {
        $open=Start-Process -FilePath $exe -WorkingDirectory (Get-Location).Path -ArgumentList @('--scene','isla-vista','--cam-preset','29','--realtime','--dlss','rr') -WindowStyle Hidden -PassThru
        Write-Output 'Requested the palm study in the existing Studio window. Camera tour skipped.'
        return
    }
    $tour='isla-vista:29=studio-grove.png;isla-vista:30=studio-root.png;isla-vista:24=studio-scar.png'
    $job=Start-Process -FilePath $exe -WorkingDirectory (Get-Location).Path -ArgumentList @('--scene','isla-vista','--realtime','--cam-preset','29','--dlss','rr','--no-dlss-fg','--width','1280','--height','720','--scale','1','--studio-tour',$tour,'--tour-frames','64') -WindowStyle Hidden -Wait -PassThru
    if($job.ExitCode){throw "Studio failed. Exit code $($job.ExitCode)"}
    $stops=Select-String -Path cybrvybe_engine.log -Pattern 'Captured stop'
    if($stops.Count -ne 3){throw 'Missing Studio frames'}
    $stops | ForEach-Object {$_.Line}
} finally {Pop-Location}
