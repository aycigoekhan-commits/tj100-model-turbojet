# Montaj: girisim kontrolu + gorseller (SolidWorks acik, Turbojet_Montaj aktif/acik olmali)
$ErrorActionPreference = 'Stop'
$BF = [Reflection.BindingFlags]
function I($o, [string]$m) {
    $a = New-Object 'object[]' $args.Count
    for ($k = 0; $k -lt $args.Count; $k++) { $v = $args[$k]; if ($null -ne $v -and $v -is [psobject]) { $v = $v.psobject.BaseObject }; $a[$k] = $v }
    return [System.__ComObject].InvokeMember($m, $BF::InvokeMethod, $null, $o, $a)
}
function G($o, [string]$p) { return [System.__ComObject].InvokeMember($p, $BF::GetProperty, $null, $o, $null) }
function S($o, [string]$p, $v) { if ($null -ne $v -and $v -is [psobject]) { $v = $v.psobject.BaseObject }; [void][System.__ComObject].InvokeMember($p, $BF::SetProperty, $null, $o, @(, $v)) }

$OutDir = Join-Path $PSScriptRoot 'cad'
$sw = [System.Runtime.InteropServices.Marshal]::GetActiveObject('SldWorks.Application')
$apath = Join-Path $OutDir 'Turbojet_Montaj.SLDASM'
$asm = $null; $d = I $sw 'GetFirstDocument'
while ($d) { if ((I $d 'GetPathName') -eq $apath) { $asm = $d }; $d = I $d 'GetNext' }
if (-not $asm) { throw 'Montaj acik degil' }

# --- Girisim kontrolu ---
$idm = G $asm 'InterferenceDetectionManager'
S $idm 'TreatCoincidenceAsInterference' $false
S $idm 'IncludeMultibodyPartInterferences' $false
$ints = I $idm 'GetInterferences'
$n = if ($ints) { @($ints).Count } else { 0 }
Write-Host "Girisim sayisi: $n"
foreach ($x in @($ints)) {
    if (-not $x) { continue }
    $comps = @(G $x 'Components') | ForEach-Object { G $_ 'Name2' }
    Write-Host ("  {0}  hacim: {1:N2} mm3" -f ($comps -join ' <-> '), ((G $x 'Volume') * 1e9))
}
[void](I $idm 'Done')

# --- Gorseller ---
function Snap([string]$file) {
    [void](I $asm 'ShowNamedView2' '' 7); [void](I $asm 'ViewZoomtofit2')
    $p = Join-Path $OutDir $file
    if (Test-Path $p) { Remove-Item $p -Force }
    [void](I $asm 'SaveAs3' $p 0 1)
    Write-Host ("  gorsel: {0} {1}" -f $file, $(if (Test-Path $p) { 'OK' } else { 'YOK' }))
}
$comps = @(I $asm 'GetComponents' $true)
function Show-Only([string[]]$hide) {
    foreach ($c in $comps) { $nm = G $c 'Name2'; S $c 'Visible' $(if ($hide -contains ($nm -replace '-\d+$', '')) { 0 } else { 1 }) }
    [void](I $asm 'GraphicsRedraw2')
}
Show-Only @();                                          Snap 'gorsel_1_dis.png'
Show-Only @('Govde');                                   Snap 'gorsel_2_govdesiz.png'
Show-Only @('Govde', 'Yanma_Odasi', 'Mil_Tuneli');      Snap 'gorsel_3_rotor.png'
Show-Only @()
[void](I $asm 'ShowNamedView2' '' 7); [void](I $asm 'ViewZoomtofit2')
try { [void](I $asm 'Save2' $true); Write-Host '  montaj kaydedildi' } catch { Write-Host "  montaj kaydedilemedi: $($_.Exception.Message)" }
