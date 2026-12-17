# Rebuild the local 6570 planting from the approved courtyard and lawn.
param([string]$Blender='C:/Program Files/Blender Foundation/Blender 4.5/blender.exe',[switch]$ReuseMaps)
$ErrorActionPreference='Stop'
Push-Location (Resolve-Path "$PSScriptRoot/../../..")
try {
    $lab='renders/6570/palms'
    New-Item -ItemType Directory -Force -Path $lab | Out-Null
    function Invoke-PalmStep([string]$Name,[string[]]$Options=@(),[switch]$Model) {
        $file="$PSScriptRoot/$Name.py"
        $log="$lab/$Name.log"
        if ($Model) { & $Blender --background --factory-startup --python-exit-code 1 --python $file -- @Options *> $log }
        else { python $file @Options *> $log }
        if ($LASTEXITCODE) { throw "Failed $Name. See $log" }
        Write-Output "Completed $Name"
    }
    Invoke-PalmStep palm_views cameras
    if (!$ReuseMaps) { Invoke-PalmStep palm_skin @('--prepare') }
    Invoke-PalmStep palm6570 -Model
    Invoke-PalmStep export @('../isla-63/world/block/tour','--stage') -Model
    Invoke-PalmStep roughness
    Invoke-PalmStep relief
    Invoke-PalmStep finish_response @('--reuse')
    Invoke-PalmStep surface_optics
    Invoke-PalmStep palm_skin
    Invoke-PalmStep cycles_finishes -Model
    & "$PSScriptRoot/install.ps1"
} finally { Pop-Location }
