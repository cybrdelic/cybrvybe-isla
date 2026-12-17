$ErrorActionPreference = 'Stop'
Push-Location (Resolve-Path "$PSScriptRoot/../../..")
$assetLease = $null
try {
    $from = 'renders/relief/assets/isla_vista'
    $to = 'assets/isla_vista'
    python "$PSScriptRoot/audit_finishes.py" --relief
    if ($LASTEXITCODE -ne 0) { throw 'Staged material audit failed' }
    # Same Windows byte-range lock as growth_site.py. Do not hold during rendering.
    $assetLease = [IO.File]::Open((Join-Path (Get-Location) 'build-fast/publish-assets.lock'),
        [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::ReadWrite)
    $deadline = [DateTime]::UtcNow.AddMinutes(5)
    while ($true) {
        try { $assetLease.Lock(0,1); break }
        catch [IO.IOException] {
            if ([DateTime]::UtcNow -ge $deadline) { throw }
            Start-Sleep -Milliseconds 500
        }
    }
    New-Item -ItemType Directory -Path "$to/maps" -Force | Out-Null
    # Leave a failed install marked until a complete pack passes the audit.
    Set-Content -LiteralPath "$to/.publishing" -Value 'Installing audited block'
    Copy-Item -Path "$from/maps/*" -Destination "$to/maps" -Force
    foreach ($item in 'block.bin','cameras.txt','interior.txt','finishes.json','export.json','block.gltf') {
        Copy-Item -LiteralPath "$from/$item" -Destination "$to/$item" -Force
    }
    python "$PSScriptRoot/audit_finishes.py" --installed --relief
    if ($LASTEXITCODE -ne 0) { throw 'Installed material audit failed' }
    Remove-Item -LiteralPath "$to/.publishing"
} finally {
    if ($null -ne $assetLease) { $assetLease.Dispose() }
    Pop-Location
}
