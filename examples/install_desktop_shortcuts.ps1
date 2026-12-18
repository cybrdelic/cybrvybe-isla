<#
.SYNOPSIS
    Creates branded Windows Desktop shortcuts for every CYBRVYBE Isla standalone example
    under Desktop\CYBR Examples\05 Cybrvybe-Isla\.
#>
[CmdletBinding()]
param(
    [string]$DesktopRoot = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'CYBR Examples\05 Cybrvybe-Isla')
)

$ErrorActionPreference = 'Stop'
$examplesDir = $PSScriptRoot
$repoRoot    = Split-Path -Parent $examplesDir
$pythonExe   = (Get-Command python -ErrorAction Stop).Source

$iconCandidate = Join-Path (Split-Path -Parent $repoRoot) 'shortcut-icons\isla-vista.ico'
$iconLoc = if (Test-Path $iconCandidate) { "$iconCandidate,0" } else { "$env:SystemRoot\System32\SHELL32.dll,21" }

New-Item -ItemType Directory -Force -Path $DesktopRoot | Out-Null
$wsh = New-Object -ComObject WScript.Shell

function New-Shortcut {
    param([string]$Name, [string]$Target, [string]$Arguments, [string]$WorkingDir, [string]$Description)
    $lnkPath = Join-Path $DesktopRoot "$Name.lnk"
    $sc = $wsh.CreateShortcut($lnkPath)
    $sc.TargetPath       = $Target
    $sc.Arguments        = $Arguments
    $sc.WorkingDirectory = $WorkingDir
    $sc.IconLocation     = $iconLoc
    $sc.Description      = $Description
    $sc.Save()
    Write-Host "  [OK] $lnkPath"
}

Write-Host "Installing CYBRVYBE Isla example shortcuts -> $DesktopRoot"

New-Shortcut `
    -Name '01 Coastal Salinity PBR Swatches' `
    -Target $pythonExe `
    -Arguments "`"$(Join-Path $examplesDir '01_coastal_salinity_swatches.py')`" --show" `
    -WorkingDir $examplesDir `
    -Description 'Non-destructive 512^2 Fan Palm bark & Del Playa stucco salinity sweep (0.0 -> 0.9)'

New-Shortcut `
    -Name '02 Isla Plugin & Assets Self-Test' `
    -Target $pythonExe `
    -Arguments "`"$(Join-Path $examplesDir '02_isla_plugin_and_assets_check.py')`" --pause" `
    -WorkingDir $examplesDir `
    -Description 'Verify D:/cybr-assets junctions & run cybrvybe_isla.exe --self-test'

New-Shortcut `
    -Name '03 Del Playa Live RT Studio' `
    -Target $pythonExe `
    -Arguments "`"$(Join-Path $examplesDir '03_del_playa_headless_preview.py')`" --interactive" `
    -WorkingDir $examplesDir `
    -Description 'Launch live interactive Del Playa / Isla Vista RT Studio'

New-Shortcut `
    -Name 'Run All Isla Examples (Headless Verify)' `
    -Target $pythonExe `
    -Arguments "`"$(Join-Path $examplesDir 'run_all.py')`" --pause" `
    -WorkingDir $examplesDir `
    -Description 'Run all 3 CYBRVYBE Isla standalone examples in headless verification mode'

Write-Host "Installed 4 CYBRVYBE Isla shortcuts successfully."
