# Montajdan secili parcalarin belirli bir standart gorunumde resmini alir.
# Kullanim: snap_views.ps1 -Asm cad_v2\Turbojet_Montaj_v2.SLDASM -Show Turbin,NGV_Stator -View 5 -Out cad_v2\v2_4_turbin_ust.png
# View: 1 On, 2 Arka, 3 Sol, 4 Sag, 5 Ust, 6 Alt, 7 Izometrik
param([string]$Asm, [string[]]$Show, [int]$View = 7, [string]$Out)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Show = @($Show | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$apath = (Resolve-Path (Join-Path $PSScriptRoot $Asm)).Path
$doc = I $sw 'OpenDoc' $apath 2
if (-not $doc) { throw "Acilamadi: $apath" }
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
Write-Host ("gorsel: {0} {1}" -f $Out, $(if (Test-Path $p) { 'OK' } else { 'YOK' }))
