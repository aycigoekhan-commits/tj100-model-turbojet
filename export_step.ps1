# CFD/ag araclari icin STEP (AP214) disa aktarim: tum parcalar + montaj
# Kullanim: export_step.ps1 -Dir cad_v2 -Asm Turbojet_Montaj_v2
param([string]$Dir, [string]$Asm)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$src = Join-Path $PSScriptRoot $Dir
$dst = Join-Path $src 'step'
New-Item -ItemType Directory -Force $dst | Out-Null
$files = @(Get-ChildItem $src -Filter *.SLDPRT) + @(Get-Item (Join-Path $src "$Asm.SLDASM"))
foreach ($f in $files) {
    $type = if ($f.Extension -eq '.SLDASM') { 2 } else { 1 }
    $doc = I $sw 'OpenDoc' $f.FullName $type
    if (-not $doc) { Write-Host "acilamadi: $($f.Name)"; continue }
    $out = Join-Path $dst ($f.BaseName + '.step')
    if (Test-Path $out) { Remove-Item $out -Force }
    [void](I $doc 'SaveAs3' $out 0 1)
    $ok = Test-Path $out
    Write-Host ("{0,-32} {1}" -f ($f.BaseName + '.step'), $(if ($ok) { '{0:N0} kB' -f ((Get-Item $out).Length / 1kb) } else { 'YOK' }))
}
