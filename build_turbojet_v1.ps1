# Basit turbojet - SolidWorks COM ile otomatik modelleme (PowerShell 5.1)
# Eksen: motor ekseni = model X, yaricap = Y. Olculer mm (API icin m'ye cevrilir).
# Kullanim: SolidWorks acikken
#   powershell -ExecutionPolicy Bypass -File build_turbojet.ps1 [-Only Mil,Govde] [-SkipAssembly]
param([string[]]$Only = @(), [switch]$SkipAssembly)

$ErrorActionPreference = 'Stop'
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })   # -File ile virgullu liste tek dize gelir
$OutDir = Join-Path $PSScriptRoot 'cad'
New-Item -ItemType Directory -Force $OutDir | Out-Null
$LogFile = Join-Path $OutDir 'build_log.txt'
function Log($m) { $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $line; Add-Content -Path $LogFile -Value $line }

# --- COM gec baglama yardimcilari (SolidWorks tip bilgisi PowerShell ile uyumsuz) ---
$BF = [Reflection.BindingFlags]
function I($o, [string]$m) {
    $a = New-Object 'object[]' $args.Count
    for ($k = 0; $k -lt $args.Count; $k++) { $v = $args[$k]; if ($null -ne $v -and $v -is [psobject]) { $v = $v.psobject.BaseObject }; $a[$k] = $v }
    return [System.__ComObject].InvokeMember($m, $BF::InvokeMethod, $null, $o, $a)
}
function G($o, [string]$p) { return [System.__ComObject].InvokeMember($p, $BF::GetProperty, $null, $o, $null) }
function S($o, [string]$p, $v) {
    if ($null -ne $v -and $v -is [psobject]) { $v = $v.psobject.BaseObject }
    [void][System.__ComObject].InvokeMember($p, $BF::SetProperty, $null, $o, @(, $v))
}

$sw = [System.Runtime.InteropServices.Marshal]::GetActiveObject('SldWorks.Application')
$math = I $sw 'GetMathUtility'
$tplDir = 'C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2027\templates'
$PrtTpl = (Get-ChildItem $tplDir -Filter *.PRTDOT | Select-Object -First 1).FullName
$AsmTpl = (Get-ChildItem $tplDir -Filter *.ASMDOT | Select-Object -First 1).FullName
$PI2 = 2 * [Math]::PI
function M([double]$mm) { return [double]($mm / 1000.0) }

# ---------------- Yardimci fonksiyonlar ----------------
function New-PartDoc { $d = I $sw 'NewDocument' $PrtTpl 0 ([double]0) ([double]0); if (-not $d) { throw 'NewDocument basarisiz' }; return $d }

function Get-Planes($doc) {
    $list = @(); $f = I $doc 'FirstFeature'
    while ($f) { if ((I $f 'GetTypeName2') -eq 'RefPlane') { $list += $f }; $f = I $f 'GetNextFeature' }
    return $list   # [0]=Front(XY) [1]=Top(XZ) [2]=Right(YZ)
}

function Sel($feat, [bool]$append = $false, [int]$mark = 0) { [void](I $feat 'Select2' $append $mark) }
function Clear($doc) { [void](I $doc 'ClearSelection2' $true) }

function Start-Sketch($doc, $planeFeat) {
    Clear $doc; Sel $planeFeat
    $sm = G $doc 'SketchManager'
    [void](I $sm 'InsertSketch' $true)
    S $sm 'AddToDB' $true
    $sk = G $sm 'ActiveSketch'
    if (-not $sk) { throw 'Taslak acilamadi' }
    $script:Xf = G $sk 'ModelToSketchTransform'
    $script:SM = $sm
}

# model koordinati (mm) -> taslak koordinati (m)
function To-Sk([double]$x, [double]$y, [double]$z) {
    $p = I $math 'CreatePoint' ([double[]]@((M $x), (M $y), (M $z)))
    $q = I $p 'MultiplyTransform' $script:Xf
    $a = G $q 'ArrayData'
    return @([double]$a[0], [double]$a[1])
}

# pts: @(@(x,y,z), ...) model mm
function Add-Poly($doc, $pts, [bool]$closed = $true) {
    $n = $pts.Count; $last = if ($closed) { $n } else { $n - 1 }
    for ($i = 0; $i -lt $last; $i++) {
        $j = ($i + 1) % $n
        $a = To-Sk $pts[$i][0] $pts[$i][1] $pts[$i][2]
        $b = To-Sk $pts[$j][0] $pts[$j][1] $pts[$j][2]
        $seg = I $script:SM 'CreateLine' $a[0] $a[1] ([double]0) $b[0] $b[1] ([double]0)
        if (-not $seg) { throw "CreateLine basarisiz (nokta $i)" }
    }
}

function Add-AxisLine($doc, [double]$x1, [double]$x2) {
    $a = To-Sk $x1 0 0; $b = To-Sk $x2 0 0
    [void](I $script:SM 'CreateCenterLine' $a[0] $a[1] ([double]0) $b[0] $b[1] ([double]0))
}

function End-Sketch($doc) {
    S $script:SM 'AddToDB' $false
    [void](I $script:SM 'InsertSketch' $true)
    return (I $doc 'FeatureByPositionReverse' 0)
}

function Revolve($doc, $sk, [bool]$thin = $false, [double]$thinMm = 0) {
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureRevolve2' $true $true $thin $false $false $false 0 0 ([double]$PI2) ([double]0) `
        $false $false ([double]0) ([double]0) 2 (M $thinMm) (M $thinMm) $true $false $true
    if (-not $f) { throw "Revolve basarisiz ($(G $sk 'Name'))" }
    return $f
}

function Extrude-Mid($doc, $sk, [double]$depthMm) {
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureExtrusion3' $true $false $false 6 0 (M $depthMm) ([double]0) `
        $false $false $false $false ([double]0) ([double]0) $false $false $false $false `
        $true $true $true 0 ([double]0) $false
    if (-not $f) { throw "Extrude basarisiz ($(G $sk 'Name'))" }
    return $f
}

function Add-XAxis($doc) {
    $pl = Get-Planes $doc
    Clear $doc; Sel $pl[0]; Sel $pl[1] $true
    [void](I $doc 'InsertAxis2' $true)
    $ax = I $doc 'FeatureByPositionReverse' 0
    if ((I $ax 'GetTypeName2') -ne 'RefAxis') { throw "Eksen olusmadi ($(I $ax 'GetTypeName2'))" }
    return $ax
}

function Add-OffsetPlane($doc, $baseFeat, [double]$offMm) {
    Clear $doc; Sel $baseFeat
    $fm = G $doc 'FeatureManager'
    $p = I $fm 'InsertRefPlane' 8 (M $offMm) 0 ([double]0) 0 ([double]0)
    if (-not $p) { throw 'Referans duzlem olusmadi' }
    return (I $doc 'FeatureByPositionReverse' 0)
}

function Pattern-Circ($doc, $axisFeat, $feat, [int]$n) {
    [void](I $doc 'ForceRebuild3' $false)
    $axF = I $doc 'FeatureByName' (G $axisFeat 'Name')
    $fF = I $doc 'FeatureByName' (G $feat 'Name')
    Clear $doc
    $s1 = I $axF 'Select2' $true 1; $s2 = I $fF 'Select2' $true 4
    if (-not ($s1 -and $s2)) { throw "Desen icin secim basarisiz (eksen=$s1, ozellik=$s2)" }
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureCircularPattern4' $n ([double]$PI2) $false 'NULL' $false $true $false
    if (-not $f) { throw "Dairesel desen basarisiz ($(G $feat 'Name'))" }
    return $f
}

function Set-Mat($doc, [string]$mat) {
    try {
        $cm = G $doc 'ConfigurationManager'; $cfg = G (G $cm 'ActiveConfiguration') 'Name'
        I $doc 'SetMaterialPropertyName2' $cfg 'SOLIDWORKS Materials' $mat | Out-Null
        Log "  malzeme: $mat"
    } catch { Log "  malzeme atanamadi ($mat): $($_.Exception.Message)" }
}

function Report-Part($doc, [string]$name) {
    [void](I $doc 'ForceRebuild3' $false)
    $bodies = I $doc 'GetBodies2' 0 $true
    $nb = if ($bodies) { @($bodies).Count } else { 0 }
    $box = I $doc 'GetPartBox' $true
    $bb = if ($box) { 'X {0:N1}..{1:N1} | Y {2:N1}..{3:N1} | Z {4:N1}..{5:N1} mm' -f ($box[0]*1000), ($box[3]*1000), ($box[1]*1000), ($box[4]*1000), ($box[2]*1000), ($box[5]*1000) } else { '?' }
    $mass = '?'
    try { $mp = I (G $doc 'Extension') 'CreateMassProperty'; if ($mp) { $mass = '{0:N3} kg' -f (G $mp 'Mass') } } catch {}
    Log "  $name -> govde sayisi: $nb | $bb | kutle: $mass"
}

function Save-Part($doc, [string]$name) {
    $path = Join-Path $OutDir "$name.SLDPRT"
    if (Test-Path $path) { Remove-Item $path -Force }
    $err = I $doc 'SaveAs3' $path 0 1
    if (-not (Test-Path $path)) { throw "Kaydedilemedi: $path (kod $err)" }
    Log "  kaydedildi: $name.SLDPRT"
    return $path
}

# ---------------- Parcalar ----------------
$Parts = [ordered]@{}

$Parts['Mil'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(10,0,0), @(197,0,0), @(197,4,0), @(10,4,0))
    Add-AxisLine $d 0 240
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    Set-Mat $d ('AISI 4340 ' + [char]0x00C7 + 'elik, normalize')
    return $d
}

$Parts['Kompresor_Carki'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    # gobek
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(18,4,0), @(18,8,0), @(26,9.5,0), @(32,13,0), @(36,18,0), @(39,25,0), @(41,33,0), @(45,33,0), @(45,4,0))
    Add-AxisLine $d 0 60
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    # kanat (meridyen profili, radyal duz kanat)
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(18,7.5,0), @(18,23.4,0), @(26,24,0), @(32,26.5,0), @(36,29.5,0), @(39,33,0), @(41,33,0),
                  @(39,24.5,0), @(36,17.5,0), @(32,12.5,0), @(26,9,0))
    $sk2 = End-Sketch $d; $blade = Extrude-Mid $d $sk2 1.2
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 12)
    Set-Mat $d '7075-T6 (SN)'
    return $d
}

$Parts['Govde'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(0,30,0), @(8,26.5,0), @(18,24.9,0), @(26,25.5,0), @(32,28,0), @(36,31.5,0), @(37.5,35,0),
                  @(37.5,48,0), @(48,55,0), @(175,55,0), @(184,33.5,0), @(205,33.5,0), @(235,25.5,0)) $false
    Add-AxisLine $d 0 240
    $sk = End-Sketch $d; [void](Revolve $d $sk $true 2.0)
    Set-Mat $d 'AISI 304'
    return $d
}

$Parts['Mil_Tuneli'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(42.5,35,0), @(42.5,46,0), @(49,46,0), @(49,10,0), @(172,10,0), @(172,6,0),
                  @(47,6,0), @(47,44,0), @(44.5,44,0), @(44.5,35,0))
    Add-AxisLine $d 0 240
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

$Parts['Yanma_Odasi'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(179.3,31.6,0), @(166,46,0), @(70,46,0), @(60,38,0), @(60,24,0), @(70,16,0), @(166,16,0), @(179.3,18.9,0)) $false
    Add-AxisLine $d 0 240
    $sk = End-Sketch $d; [void](Revolve $d $sk $true 1.2)
    Set-Mat $d 'AISI 304'
    return $d
}

$Parts['NGV_Stator'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(180,18.4,0), @(186,18.4,0), @(186,19.5,0), @(180,19.5,0))
    Add-Poly $d @(@(180,31.0,0), @(186,31.0,0), @(186,32.2,0), @(180,32.2,0))
    Add-AxisLine $d 0 240
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    $plane = Add-OffsetPlane $d $pl[1] 25.25
    Start-Sketch $d $plane
    Add-Poly $d @(@(180.5,25.25,3), @(181.7,25.25,3), @(185.5,25.25,-3), @(184.3,25.25,-3))
    $sk2 = End-Sketch $d; $vane = Extrude-Mid $d $sk2 13.2
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 21)
    Set-Mat $d 'AISI 304'
    return $d
}

$Parts['Turbin'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(186.5,4,0), @(186.5,12,0), @(188,20,0), @(194,20,0), @(196,12,0), @(196,4,0))
    Add-AxisLine $d 0 240
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    $plane = Add-OffsetPlane $d $pl[1] 25.6
    Start-Sketch $d $plane
    Add-Poly $d @(@(188.5,25.6,-3), @(189.7,25.6,-3), @(193.5,25.6,3), @(192.3,25.6,3))
    $sk2 = End-Sketch $d; $blade = Extrude-Mid $d $sk2 12.6
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 27)
    Set-Mat $d 'AISI 304'
    return $d
}

$Parts['Kuyruk_Konisi'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(198,0,0), @(198,19,0), @(235,10,0), @(240,0,0))
    Add-AxisLine $d 0 250
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    # 3 destek kolu
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(203,16,0), @(209,15,0), @(209,31,0), @(203,31.6,0))
    $sk2 = End-Sketch $d; $strut = Extrude-Mid $d $sk2 1.5
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $strut 3)
    Set-Mat $d 'AISI 304'
    return $d
}

# ---------------- Calistir ----------------
Log "==== Turbojet modelleme basladi ===="
$Saved = [ordered]@{}
foreach ($name in $Parts.Keys) {
    $existing = Join-Path $OutDir "$name.SLDPRT"
    if ($Only.Count -gt 0 -and $Only -notcontains $name) {
        if (Test-Path $existing) { $Saved[$name] = $existing }
        continue
    }
    Log "-- $name"
    try {
        $doc = & $Parts[$name]
        Report-Part $doc $name
        $Saved[$name] = Save-Part $doc $name
    } catch {
        Log "  HATA: $($_.Exception.Message)"
        if ($_.Exception.InnerException) { Log "  ic hata: $($_.Exception.InnerException.Message)" }
        Log "  satir: $($_.InvocationInfo.ScriptLineNumber)"
    }
}

if (-not $SkipAssembly) {
    Log "-- Montaj"
    try {
        foreach ($p in $Saved.Values) { [void](I $sw 'OpenDoc' $p 1) }   # parcalar bellekte acik olmali
        $asm = I $sw 'NewDocument' $AsmTpl 0 ([double]0) ([double]0)
        if (-not $asm) { throw 'Montaj belgesi olusmadi' }
        $ident = I $math 'CreateTransform' ([double[]]@(1,0,0, 0,1,0, 0,0,1, 0,0,0, 1, 0,0,0))
        foreach ($k in $Saved.Keys) {
            $c = I $asm 'AddComponent5' $Saved[$k] 0 '' $false '' ([double]0) ([double]0) ([double]0)
            if (-not $c) { Log "  bilesen eklenemedi: $k"; continue }
            S $c 'Transform2' $ident
            Clear $asm
            try { [void](I $c 'Select2' $false 0); [void](I $asm 'FixComponent') } catch { Log "  sabitlenemedi: $k" }
            Log "  eklendi + sabitlendi: $(G $c 'Name2')"
        }
        Clear $asm
        [void](I $asm 'ForceRebuild3' $false)
        [void](I $asm 'ShowNamedView2' '' 7); [void](I $asm 'ViewZoomtofit2')
        $apath = Join-Path $OutDir 'Turbojet_Montaj.SLDASM'
        if (Test-Path $apath) { Remove-Item $apath -Force }
        [void](I $asm 'SaveAs3' $apath 0 1)
        if (Test-Path $apath) { Log "  montaj kaydedildi: Turbojet_Montaj.SLDASM" } else { Log "  HATA: montaj kaydedilemedi" }
        try { $mp = I (G $asm 'Extension') 'CreateMassProperty'; if ($mp) { Log ('  toplam kutle: {0:N3} kg' -f (G $mp 'Mass')) } } catch {}
    } catch {
        Log "  HATA (montaj): $($_.Exception.Message)"
        if ($_.Exception.InnerException) { Log "  ic hata: $($_.Exception.InnerException.Message)" }
        Log "  satir: $($_.InvocationInfo.ScriptLineNumber)"
    }
}
Log "==== Bitti ===="
