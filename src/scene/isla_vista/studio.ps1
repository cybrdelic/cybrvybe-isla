# Present actual Studio frames with fixed presets, including a round trip through another scene.
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '../../..')
try {
    $tour = 'isla-vista:0=renders/studio-street.png;isla-vista:1=renders/studio-corner.png;isla-vista:2=renders/studio-front.png;isla-vista:10=renders/studio-kitchen.png;cornell=renders/studio-control.png;isla-vista:3=renders/studio-return.png'
    $job = Start-Process -FilePath ./build-fast/cybrvybe_studio.exe -ArgumentList @('--realtime','--dlss','rr','--no-dlss-fg','--width','1440','--height','810','--scale','1','--studio-tour',$tour,'--tour-frames','60') -Wait -PassThru
    Copy-Item -LiteralPath cybrvybe_engine.log -Destination renders/studio.log
    if ($job.ExitCode -ne 0) { throw "Studio failed. See renders/studio.log" }
    $stops = Select-String -Path renders/studio.log -Pattern 'Captured stop'
    if ($stops.Count -ne 6) { throw "Incomplete tour. See renders/studio.log" }
    $stops | ForEach-Object { $_.Line }
} finally {
    Pop-Location
}
