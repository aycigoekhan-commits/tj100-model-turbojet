# STL export of the printable TJ-100 parts (display / teaching model, not a running engine)
# Usage: export_stl.ps1 -Dir cad_v5 -Out print_v5\stl
param([string]$Dir = 'cad_v5', [string]$Out = 'print_v5\stl')
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$src = Join-Path $PSScriptRoot $Dir
$dst = Join-Path $PSScriptRoot $Out
New-Item -ItemType Directory -Force $dst | Out-Null
# fine STL: quality custom off -> fine (swSTLQuality = 1 coarse / 2 fine), binary, millimetres
[void](I $sw 'SetUserPreferenceIntegerValue' 78 2)     # swSTLQuality: fine
[void](I $sw 'SetUserPreferenceToggle' 69 $true)        # swSTLBinaryFormat
[void](I $sw 'SetUserPreferenceIntegerValue' 79 2)      # swExportStlUnits: 2 = mm
$parts = 'Outer_Casing','Compressor_Cover','Compressor_Impeller','Diffuser','Combustor','NGV_Stator','Turbine',
         'Nozzle','Tail_Cone','Shaft_Tunnel','Spinner_Nut','Rear_Nut','Rear_Spacer','Front_Shim'
foreach ($p in $parts) {
    $f = Join-Path $src "$p.SLDPRT"
    $doc = I $sw 'OpenDoc' $f 1
    if (-not $doc) { Write-Host "could not open: $p"; continue }
    $o = Join-Path $dst "$p.stl"
    if (Test-Path $o) { Remove-Item $o -Force }
    [void](I $doc 'SaveAs3' $o 0 1)
    [void](I $sw 'CloseDoc' (G $doc 'GetTitle'))
    Write-Host ("{0,-24} {1}" -f $p, $(if (Test-Path $o) { '{0:N0} kB' -f ((Get-Item $o).Length / 1kb) } else { 'MISSING' }))
}
