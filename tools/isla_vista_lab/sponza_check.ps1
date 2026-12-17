# Run the same scene switch as the Studio dropdown in a separate instance.
$ErrorActionPreference = 'Stop'
Push-Location (Resolve-Path "$PSScriptRoot/../../..")
try {
    $folder = 'renders/6570'
    $route = 'sponza=renders/6570/studio-sponza-start.png;isla-vista:17=renders/6570/studio-6570.png;sponza=renders/6570/studio-sponza-return.png'
    $job = Start-Process -FilePath ./build-fast/cybrvybe_studio.exe -ArgumentList @('--realtime','--dlss','rr','--no-dlss-fg','--width','1120','--height','840','--scale','1','--studio-tour',$route,'--tour-frames','64') -Wait -PassThru -WindowStyle Hidden
    Copy-Item -LiteralPath cybrvybe_engine.log -Destination "$folder/switch.log"
    if ($job.ExitCode) {throw "Studio exited with $($job.ExitCode)"}
    $stops = Select-String -Path "$folder/switch.log" -Pattern 'Captured stop'
    if ($stops.Count -ne 3) {throw 'Incomplete camera tour'}
    $stops | ForEach-Object {$_.Line}
} finally {Pop-Location}
