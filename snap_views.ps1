# Saves an image of selected parts of an assembly in a standard view.
# Usage: snap_views.ps1 -Asm cad_v5\Turbojet_Assembly_v5.SLDASM -Show Turbine,NGV_Stator -View 5 -Out cad_v5\v5_4_turbine_top.png
# View: 1 Front, 2 Back, 3 Left, 4 Right, 5 Top, 6 Bottom, 7 Isometric
param([string]$Asm, [string[]]$Show, [int]$View = 7, [string]$Out)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Show = @($Show | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$apath = (Resolve-Path (Join-Path $PSScriptRoot $Asm)).Path
$doc = I $sw 'OpenDoc' $apath 2
if (-not $doc) { throw "Could not open: $apath" }
foreach ($c in @(I $doc 'GetComponents' $true)) {
    $nm = (G $c 'Name2') -replace '-\d+$', ''
    S $c 'Visible' $(if ($Show -contains $nm) { 1 } else { 0 })
}
[void](I $doc 'GraphicsRedraw2')
[void](I $doc 'ShowNamedView2' '' $View); [void](I $doc 'ViewZoomtofit2')
$p = Join-Path $PSScriptRoot $Out
if (Test-Path $p) { Remove-Item $p -Force }
[void](I $doc 'SaveAs3' $p 0 1)
foreach ($c in @(I $doc 'GetComponents' $true)) { S $c 'Visible' 1 }
[void](I $doc 'ShowNamedView2' '' 7); [void](I $doc 'ViewZoomtofit2')
Write-Host ("image: {0} {1}" -f $Out, $(if (Test-Path $p) { 'OK' } else { 'MISSING' }))
