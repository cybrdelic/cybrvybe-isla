# Restore missing local Intel packs when bootstrapping this separate worktree.
# Leave existing files alone. A mismatched pack needs a clean matching glTF.
$ErrorActionPreference='Stop'
$root = (Resolve-Path "$PSScriptRoot/../../..").Path
$src = Join-Path $root '../cybrvybe-engine/assets/intel_sponza'
$dst = Join-Path $root 'assets/intel_sponza'
if (!(Test-Path -LiteralPath $src)) {
    Write-Warning "Sponza source unavailable at $src. Install the Intel packs separately to use the Sponza dropdown."
    return
}
New-Item -ItemType Directory -Force -Path $dst | Out-Null
foreach ($name in 'NewSponza_Main_glTF_003','NewSponza_Curtains_glTF','NewSponza_IvyGrowth_glTF') {
    foreach ($ext in '.gltf','.gltf.aether') {
        $from = Join-Path $src ($name+$ext)
        $to = Join-Path $dst ($name+$ext)
        if (!(Test-Path -LiteralPath $from)) {Write-Warning "Missing $from"; continue}
        if (!(Test-Path -LiteralPath $to)) {
            Copy-Item -LiteralPath $from -Destination $to
            if ((Get-FileHash -LiteralPath $from).Hash -ne (Get-FileHash -LiteralPath $to).Hash) {throw "Sponza copy mismatch for $to"}
        }
    }
}
