# SolidWorks Simulation ile dönme (merkezkaç) gerilme analizi - doğrusal statik
# Kullanim: fea.ps1 -Part cad_v2\Turbin.SLDPRT -Rpm 103470 -Mesh 0.6 [-BoreR 4]
# Sabitleme: mil deliği (r = BoreR mm silindirik yüz) sabit. Malzeme parçadaki SolidWorks malzemesi.
# Sicaklik etkisi (termal gerilme, sicakta dusen dayanim) bu analizde YOK - sonuc oda sicakligi ozellikleriyle.
param([string]$Part, [double]$Rpm = 103470, [double]$Mesh = 0.8, [double]$BoreR = 4.0, [string]$Out = '')
. (Join-Path $PSScriptRoot 'sw_lib.ps1')

function IR($o, [string]$m) {
    # son arguman ByRef (hata kodu) olan COM cagrisi; @(donus, sonArguman)
    $n = $args.Count
    $a = New-Object 'object[]' $n
    for ($k = 0; $k -lt $n; $k++) { $v = $args[$k]; if ($null -ne $v -and $v -is [psobject]) { $v = $v.psobject.BaseObject }; $a[$k] = $v }
    $pm = New-Object Reflection.ParameterModifier $n; $pm[$n - 1] = $true
    $r = [System.__ComObject].InvokeMember($m, $BF::InvokeMethod, $null, $o, $a, @($pm), $null, $null)
    return @($r, $a[$n - 1])
}

$path = (Resolve-Path (Join-Path $PSScriptRoot $Part)).Path
$name = [IO.Path]::GetFileNameWithoutExtension($path)
Close-All
$doc = I $sw 'OpenDoc' $path 1
if (-not $doc) { throw "acilamadi: $path" }

# Simulation eklentisi
$dll = 'C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\cosworks.dll'
[void](I $sw 'LoadAddIn' $dll)
$cwAdd = I $sw 'GetAddInObject' 'SldWorks.Simulation'
if (-not $cwAdd) { throw 'Simulation eklentisi yuklenemedi' }
$cw = G $cwAdd 'CosmosWorks'
$cdoc = G $cw 'ActiveDoc'
$sm = G $cdoc 'StudyManager'
$res = IR $sm 'CreateNewStudy3' ("Donme_" + [int]$Rpm) 0 0 0
$study = $res[0]; if (-not $study) { throw "Calisma olusmadi (hata $($res[1]))" }

# mil deligi yuzu
$body = @(I $doc 'GetBodies2' 0 $true)[0]
$bore = $null
foreach ($f in @(I $body 'GetFaces')) {
    $s = I $f 'GetSurface'
    if (I $s 'IsCylinder') {
        $p = G $s 'CylinderParams'
        if ([Math]::Abs($p[6] * 1000 - $BoreR) -lt 0.05 -and [Math]::Abs($p[3]) -gt 0.99) { $bore = $f; break }
    }
}
if (-not $bore) { throw "r=$BoreR mm mil deligi yuzu bulunamadi" }

$lr = G $study 'LoadsAndRestraintsManager'
$r1 = IR $lr 'AddRestraint' 0 ([object[]]@($bore)) $null 0
if (-not $r1[0]) { throw "Sabitleme eklenemedi (hata $($r1[1]))" }
$r2 = IR $lr 'AddCentrifugalForce' $bore 0
$cf = $r2[0]; if (-not $cf) { throw "Merkezkac yuku eklenemedi (hata $($r2[1]))" }
[void](I $cf 'CFForceBeginEdit')
S $cf 'Unit' 0                                   # SI: rad/s
S $cf 'AngularVelocity' ([double]($Rpm * 2 * [Math]::PI / 60))
$e = I $cf 'CFForceEndEdit'
Write-Host ("merkezkac yuku: {0:N1} rad/s (EndEdit kodu {1})" -f ($Rpm * 2 * [Math]::PI / 60), $e)

$msh = G $study 'Mesh'
S $msh 'Quality' 1                               # yuksek kalite (2. derece)
$t0 = Get-Date
$mr = I $study 'CreateMesh' 0 ([double]$Mesh) ([double]($Mesh * 0.05))
Write-Host ("ag: kod {0}, eleman {1}, dugum {2}, sure {3:N0} s" -f $mr, (G $msh 'ElementCount'), (G $msh 'NodeCount'), ((Get-Date) - $t0).TotalSeconds)
if ($mr -ne 0) { throw "Ag olusturulamadi (kod $mr)" }

$t0 = Get-Date
$ra = I $study 'RunAnalysis'
Write-Host ("cozum: kod {0}, sure {1:N0} s" -f $ra, ((Get-Date) - $t0).TotalSeconds)
if ($ra -ne 0) { throw "Cozum basarisiz (kod $ra)" }

$rs = G $study 'Results'
$vm = (IR $rs 'GetMinMaxStress' 9 0 1 $null 3 0)[0]         # von Mises, N/mm2
$ds = (IR $rs 'GetMinMaxDisplacement' 3 1 $null 0 0)[0]      # URES, mm
$line = "{0} @ {1:N0} rpm, ag {2} mm: von Mises maks {3:N1} MPa (dugum {4}), yer degistirme maks {5:N4} mm" -f `
    $name, $Rpm, $Mesh, $vm[3], $vm[2], $ds[3]
Write-Host $line
if ($Out) { Add-Content -Path (Join-Path $PSScriptRoot $Out) -Value $line -Encoding utf8 }
try { [void](I $doc 'Save2' $true) } catch {}
