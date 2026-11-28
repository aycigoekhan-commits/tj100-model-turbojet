# SolidWorks COM modelling library (PowerShell 5.1) - dot-sourced by the build_*.ps1 scripts.
# All dimensions in mm, given in model coordinates; converted to m for the API.
# Engine axis = model X, radius = Y; profiles are drawn on the Front Plane (XY).

$ErrorActionPreference = 'Stop'
$BF = [Reflection.BindingFlags]

# --- COM late-binding helpers (SolidWorks type info does not work well with PowerShell) ---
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

function Init-Log([string]$outDir) {
    New-Item -ItemType Directory -Force $outDir | Out-Null
    $script:OutDir = $outDir
    $script:LogFile = Join-Path $outDir 'build_log.txt'
}
function Log($m) { $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m; Write-Host $line; Add-Content -Path $script:LogFile -Value $line }

# ---------------- Document / selection ----------------
function New-PartDoc { $d = I $sw 'NewDocument' $PrtTpl 0 ([double]0) ([double]0); if (-not $d) { throw 'NewDocument failed' }; return $d }

function Get-Planes($doc) {
    $list = @(); $f = I $doc 'FirstFeature'
    while ($f) { if ((I $f 'GetTypeName2') -eq 'RefPlane') { $list += $f }; $f = I $f 'GetNextFeature' }
    return $list   # [0]=Front(XY) [1]=Top(XZ) [2]=Right(YZ)
}
function Sel($feat, [bool]$append = $false, [int]$mark = 0) { [void](I $feat 'Select2' $append $mark) }
function Clear($doc) { [void](I $doc 'ClearSelection2' $true) }

# ---------------- Sketch ----------------
function Start-Sketch($doc, $planeFeat) {
    Clear $doc; Sel $planeFeat
    $sm = G $doc 'SketchManager'
    [void](I $sm 'InsertSketch' $true)
    S $sm 'AddToDB' $true
    $sk = G $sm 'ActiveSketch'
    if (-not $sk) { throw 'Sketch could not be opened' }
    $script:Xf = G $sk 'ModelToSketchTransform'
    $script:SM = $sm
}

# model coordinate (mm) -> sketch coordinate (m)
function To-Sk([double]$x, [double]$y, [double]$z) {
    $p = I $math 'CreatePoint' ([double[]]@((M $x), (M $y), (M $z)))
    $q = I $p 'MultiplyTransform' $script:Xf
    $a = G $q 'ArrayData'
    return @([double]$a[0], [double]$a[1])
}

# pts: @(@(x,y[,z]), ...) model mm; z = 0 if omitted
function Add-Poly($doc, $pts, [bool]$closed = $true) {
    $n = $pts.Count; $last = if ($closed) { $n } else { $n - 1 }
    for ($i = 0; $i -lt $last; $i++) {
        $j = ($i + 1) % $n
        $pa = $pts[$i]; $pb = $pts[$j]
        $za = if ($pa.Count -gt 2) { $pa[2] } else { 0 }; $zb = if ($pb.Count -gt 2) { $pb[2] } else { 0 }
        $a = To-Sk $pa[0] $pa[1] $za
        $b = To-Sk $pb[0] $pb[1] $zb
        $seg = I $script:SM 'CreateLine' $a[0] $a[1] ([double]0) $b[0] $b[1] ([double]0)
        if (-not $seg) { throw "CreateLine failed (point $i)" }
    }
}

# Centre line (revolve axis) between two points on the Front Plane
function Add-CL($doc, [double]$x1, [double]$y1, [double]$x2, [double]$y2) {
    $a = To-Sk $x1 $y1 0; $b = To-Sk $x2 $y2 0
    [void](I $script:SM 'CreateCenterLine' $a[0] $a[1] ([double]0) $b[0] $b[1] ([double]0))
}
function Add-AxisLine($doc, [double]$x1, [double]$x2) { Add-CL $doc $x1 0 $x2 0 }

function End-Sketch($doc) {
    S $script:SM 'AddToDB' $false
    [void](I $script:SM 'InsertSketch' $true)
    return (I $doc 'FeatureByPositionReverse' 0)
}

# Circle/arc points (degrees; a0 -> a1, signed)
function Arc-Pts([double]$xc, [double]$yc, [double]$R, [double]$a0, [double]$a1, [int]$n = 32) {
    $pts = @()
    for ($k = 0; $k -le $n; $k++) {
        $t = ($a0 + ($a1 - $a0) * $k / $n) * [Math]::PI / 180
        $pts += , @(($xc + $R * [Math]::Cos($t)), ($yc + $R * [Math]::Sin($t)))
    }
    return $pts
}

# Cambered blade section (from the meanline angles). The section lies in the plane y = yPlane (x axial, z circumferential).
# aIn/aOut: camber line inlet/exit angle (degrees from axis; + = +z direction). The angle varies linearly.
# Thickness: tMax (at ~40 % chord), 0.15*tMax at the ends (blunt end). The centroid is shifted to z = zc.
function Blade-Pts([double]$x0, [double]$cx, [double]$yPlane, [double]$aIn, [double]$aOut, [double]$tMax,
                   [double]$zc = 0, [int]$n = 12) {
    $sub = 20; $nTot = $n * $sub      # (PowerShell variable names are case-insensitive)
    $zs = New-Object 'double[]' ($nTot + 1); $z = 0.0
    for ($k = 1; $k -le $nTot; $k++) {
        $u = ($k - 0.5) / $nTot
        $th = ($aIn + ($aOut - $aIn) * $u) * [Math]::PI / 180
        $z += [Math]::Tan($th) * $cx / $nTot; $zs[$k] = $z
    }
    $zm = 0.0; foreach ($v in $zs) { $zm += $v }; $zm /= ($nTot + 1)
    $up = @(); $lo = @()
    for ($i = 0; $i -le $n; $i++) {
        $u = $i / $n
        $th = ($aIn + ($aOut - $aIn) * $u) * [Math]::PI / 180
        $x = $x0 + $u * $cx; $zz = $zs[$i * $sub] - $zm + $zc
        $w = [Math]::Pow($u, 0.75)
        $t = 0.15 * $tMax + 0.85 * $tMax * 4 * $w * (1 - $w)
        $up += , @(($x - $t / 2 * [Math]::Sin($th)), $yPlane, ($zz + $t / 2 * [Math]::Cos($th)))
        $lo += , @(($x + $t / 2 * [Math]::Sin($th)), $yPlane, ($zz - $t / 2 * [Math]::Cos($th)))
    }
    [array]::Reverse($lo)
    return ($up + $lo)
}

# Radial diffuser vane (in the plane x = xPl, y-z polar). Camber: dtheta/dr = tan(alpha)/r,
# alpha (from radial, degrees) linear a3 -> a4 along r3 -> r4. Thickness tMax, 0.3*tMax at the ends.
function DiffVane-Pts([double]$xPl, [double]$r3, [double]$r4, [double]$a3, [double]$a4, [double]$tMax, [int]$n = 16) {
    $sub = 20; $nTot = $n * $sub; $th = 0.0
    $ths = New-Object 'double[]' ($nTot + 1)
    for ($k = 1; $k -le $nTot; $k++) {
        $u = ($k - 0.5) / $nTot; $r = $r3 + ($r4 - $r3) * $u
        $a = ($a3 + ($a4 - $a3) * $u) * [Math]::PI / 180
        $th += [Math]::Tan($a) / $r * ($r4 - $r3) / $nTot; $ths[$k] = $th
    }
    $up = @(); $lo = @()
    for ($i = 0; $i -le $n; $i++) {
        $u = $i / $n; $r = $r3 + ($r4 - $r3) * $u; $t0 = $ths[$i * $sub]
        $a = ($a3 + ($a4 - $a3) * $u) * [Math]::PI / 180
        # unit tangent (y,z): radial er and circumferential et components
        $er = @([Math]::Cos($t0), [Math]::Sin($t0)); $et = @(-[Math]::Sin($t0), [Math]::Cos($t0))
        $ty = [Math]::Cos($a) * $er[0] + [Math]::Sin($a) * $et[0]; $tz = [Math]::Cos($a) * $er[1] + [Math]::Sin($a) * $et[1]
        $ny = -$tz; $nz = $ty
        $w = [Math]::Pow($u, 0.75); $t = 0.3 * $tMax + 0.7 * $tMax * 4 * $w * (1 - $w)
        $y = $r * $er[0]; $z = $r * $er[1]
        $up += , @($xPl, ($y + $t / 2 * $ny), ($z + $t / 2 * $nz))
        $lo += , @($xPl, ($y - $t / 2 * $ny), ($z - $t / 2 * $nz))
    }
    [array]::Reverse($lo)
    return ($up + $lo)
}

# Normal distance (mm) of a model point from the active sketch plane - check that a point lies in the plane
function Sk-Z([double]$x, [double]$y, [double]$z) {
    $p = I $math 'CreatePoint' ([double[]]@((M $x), (M $y), (M $z)))
    $a = G (I $p 'MultiplyTransform' $script:Xf) 'ArrayData'
    return [double]$a[2] * 1000
}

# Reference plane at an angle to a plane, through an axis
function Add-AnglePlane($doc, $planeFeat, $axisFeat, [double]$deg) {
    [void](I $doc 'ForceRebuild3' $false)
    $plF = I $doc 'FeatureByName' (G $planeFeat 'Name'); $axF = I $doc 'FeatureByName' (G $axisFeat 'Name')
    Clear $doc
    [void](I $plF 'Select2' $false 0); [void](I $axF 'Select2' $true 1)
    $fm = G $doc 'FeatureManager'
    $p = I $fm 'InsertRefPlane' 16 ([double]($deg * [Math]::PI / 180)) 4 ([double]0) 0 ([double]0)
    if (-not $p) { throw 'Angled reference plane not created' }
    return (I $doc 'FeatureByPositionReverse' 0)
}

# Twisted blade: for each section @(y, aIn, aOut) a Blade-Pts profile in a y-plane parallel to the Top Plane, then a loft.
# All sections use the same x0/cx/tMax (the angles change from section to section).
function Loft-Blade($doc, $sections, [double]$x0, [double]$cx, [double]$tMax, [bool]$spline = $false) {
    $pl = Get-Planes $doc
    $secs = @($sections | ForEach-Object { , @($_[0], (Blade-Pts $x0 $cx $_[0] $_[1] $_[2] $tMax)) })
    return (Loft-Sections $doc $pl[1] $secs $spline)
}

# Blade profile: upper surface spline (LE->TE), TE line, lower surface spline (TE->LE), LE line.
# $pts = Blade-Pts output (first the upper surface n+1 points, then the lower surface n+1 points in reverse)
function Add-SplineProfile($doc, $pts) {
    $h = [int]($pts.Count / 2)
    $up = $pts[0..($h - 1)]; $lo = $pts[$h..($pts.Count - 1)]
    foreach ($seg in @($up, $lo)) {
        $arr = New-Object 'double[]' (3 * $seg.Count)
        for ($i = 0; $i -lt $seg.Count; $i++) { $q = To-Sk $seg[$i][0] $seg[$i][1] $seg[$i][2]; $arr[3 * $i] = $q[0]; $arr[3 * $i + 1] = $q[1]; $arr[3 * $i + 2] = 0 }
        $s = I $script:SM 'CreateSpline2' $arr $true
        if (-not $s) { throw 'Spline could not be drawn' }
    }
    foreach ($pair in @(@($up[$h - 1], $lo[0]), @($lo[$h - 1], $up[0]))) {
        $a = To-Sk $pair[0][0] $pair[0][1] $pair[0][2]; $b = To-Sk $pair[1][0] $pair[1][1] $pair[1][2]
        [void](I $script:SM 'CreateLine' $a[0] $a[1] ([double]0) $b[0] $b[1] ([double]0))
    }
}

# General loft: each section @(offset_mm, point_list[model mm, x,y,z]) - sections are drawn in planes parallel to
# $base; Sk-Z checks that the points lie in the plane.
function Loft-Sections($doc, $base, $sections, [bool]$spline = $false) {
    $names = @()
    foreach ($s in $sections) {
        $plane = Add-OffsetPlane $doc $base $s[0]
        Start-Sketch $doc $plane
        $p0 = $s[1][0]; $dz = Sk-Z $p0[0] $p0[1] $p0[2]
        if ([Math]::Abs($dz) -gt 0.01) { throw ("Section point not in plane (offset {0}, deviation {1:N3} mm)" -f $s[0], $dz) }
        if ($spline) { Add-SplineProfile $doc $s[1] } else { Add-Poly $doc $s[1] }
        $sk = End-Sketch $doc; $names += (G $sk 'Name')
    }
    [void](I $doc 'ForceRebuild3' $false)
    Clear $doc
    $first = $true
    foreach ($nm in $names) {
        $f = I $doc 'FeatureByName' $nm
        if (-not (I $f 'Select2' (-not $first) 1)) { throw "Loft section could not be selected: $nm" }
        $first = $false
    }
    $fm = G $doc 'FeatureManager'
    $loft = I $fm 'InsertProtrusionBlend2' $false $false $false ([double]1) 0 0 ([double]1) ([double]1) $true $true `
        $false ([double]0) ([double]0) 0 $true $true $true 0
    if (-not $loft) { throw 'Loft failed' }
    return $loft
}

# Row of radial holes: at x, in a thin wall at radius r, diameter d, n holes (mm). The hole is drawn at 0 degrees
# (plane y = r parallel to the Top Plane), mid-plane cut depth 4 mm (cuts only that wall), then patterned.
function Radial-Holes($doc, $ax, [double]$x, [double]$r, [double]$d, [int]$n, [double]$cutDepth = 4.0) {
    $pl = Get-Planes $doc
    $plane = Add-OffsetPlane $doc $pl[1] $r
    Start-Sketch $doc $plane
    if ([Math]::Abs((Sk-Z $x $r 0)) -gt 0.01) { throw "Hole plane wrong (r=$r)" }
    $c = To-Sk $x $r 0
    $circ = I $script:SM 'CreateCircleByRadius' $c[0] $c[1] ([double]0) (M ($d / 2))
    if (-not $circ) { throw 'Circle could not be drawn' }
    $sk = End-Sketch $doc
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $cut = I $fm 'FeatureCut4' $true $false $false 6 0 (M $cutDepth) ([double]0) $false $false $false $false `
        ([double]0) ([double]0) $false $false $false $false $false $true $true $false $false $false 0 ([double]0) $false $false
    if (-not $cut) { throw "Hole cut failed (x=$x, r=$r)" }
    if ($n -gt 1) { [void](Pattern-Circ $doc $ax $cut $n) }
    return $cut
}

# Fillet on the edges between the faces of a feature (e.g. a lofted blade) and the cylindrical surface r = rootR (disc rim).
# Edges are selected at their mid-points by ray (Entity.Select4 cannot be used with late binding).
function Root-Fillet($doc, $feat, [double]$rootR, [double]$radius) {
    [void](I $doc 'ForceRebuild3' $false)
    $f = I $doc 'FeatureByName' (G $feat 'Name')
    $pts = @()
    foreach ($face in @(I $f 'GetFaces')) {
        foreach ($e in @(I $face 'GetEdges')) {
            $adj = @(I $e 'GetTwoAdjacentFaces2')
            $isRoot = $false
            foreach ($af in $adj) {
                if (-not $af) { continue }
                $s = I $af 'GetSurface'
                if (I $s 'IsCylinder') { $cp = G $s 'CylinderParams'; if ([Math]::Abs($cp[6] * 1000 - $rootR) -lt 0.01) { $isRoot = $true } }
            }
            if (-not $isRoot) { continue }
            $c = I $e 'GetCurve'; $cp2 = I $e 'GetCurveParams2'
            $t = 0.5 * ($cp2[6] + $cp2[7])
            $ev = I $c 'Evaluate2' $t 0
            $pts += , @($ev[0], $ev[1], $ev[2])
        }
    }
    if ($pts.Count -eq 0) { throw "Root edge not found (r=$rootR)" }
    Clear $doc
    $ext = G $doc 'Extension'
    $n = 0
    # the Callout argument of SelectByID2 gives a type error with late binding -> SelectByRay (radial, inwards)
    foreach ($p in $pts) {
        $rr = [Math]::Sqrt($p[1] * $p[1] + $p[2] * $p[2]); $uy = $p[1] / $rr; $uz = $p[2] / $rr
        if (I $ext 'SelectByRay' ([double]$p[0]) ([double]($p[1] + 0.002 * $uy)) ([double]($p[2] + 0.002 * $uz)) `
              ([double]0) ([double](-$uy)) ([double](-$uz)) ([double]0.00005) 1 $true 1 0) { $n++ }
    }
    $fm = G $doc 'FeatureManager'
    $fil = I $fm 'FeatureFillet3' 195 (M $radius) ([double]0) ([double]0) 0 0 0 $null $null $null $null $null $null $null
    if (-not $fil) { throw "Fillet could not be created ($n/$($pts.Count) edges selected)" }
    Log "  root fillet: R$radius mm, $n edges"
    return (I $doc 'FeatureByPositionReverse' 0)
}

# AFTER patterning: one fillet on all non-circular edges of the cylindrical rim face r = rootR of the body
function Root-Fillet-Body($doc, [double]$rootR, [double]$radius) {
    [void](I $doc 'ForceRebuild3' $false)
    $body = @(I $doc 'GetBodies2' 0 $true)[0]
    $pts = @()
    foreach ($f in @(I $body 'GetFaces')) {
        $s = I $f 'GetSurface'
        if (-not (I $s 'IsCylinder')) { continue }
        $cp = G $s 'CylinderParams'
        if ([Math]::Abs($cp[6] * 1000 - $rootR) -gt 0.01) { continue }
        foreach ($e in @(I $f 'GetEdges')) {
            $c = I $e 'GetCurve'
            if (I $c 'IsCircle') { continue }
            $cp2 = I $e 'GetCurveParams2'
            $ev = I $c 'Evaluate2' ([double](0.5 * ($cp2[6] + $cp2[7]))) 0
            $pts += , @($ev[0], $ev[1], $ev[2])
        }
    }
    if ($pts.Count -eq 0) { throw 'Root edge not found' }
    Clear $doc; $ext = G $doc 'Extension'; $n = 0
    foreach ($p in $pts) {
        $rr = [Math]::Sqrt($p[1] * $p[1] + $p[2] * $p[2]); $uy = $p[1] / $rr; $uz = $p[2] / $rr
        if (I $ext 'SelectByRay' ([double]$p[0]) ([double]($p[1] + 0.002 * $uy)) ([double]($p[2] + 0.002 * $uz)) `
              ([double]0) ([double](-$uy)) ([double](-$uz)) ([double]0.00005) 1 $true 1 0) { $n++ }
    }
    $fm = G $doc 'FeatureManager'
    $fil = I $fm 'FeatureFillet3' 195 (M $radius) ([double]0) ([double]0) 0 0 0 $null $null $null $null $null $null $null
    if (-not $fil) { throw "Fillet could not be created ($n/$($pts.Count) edges)" }
    Log "  root fillet (body): R$radius mm, $n edges"
    return $fil
}

# Circular pattern of several features together
function Pattern-CircMulti($doc, $axisFeat, $feats, [int]$n) {
    [void](I $doc 'ForceRebuild3' $false)
    Clear $doc
    $axF = I $doc 'FeatureByName' (G $axisFeat 'Name')
    if (-not (I $axF 'Select2' $true 1)) { throw 'Axis could not be selected' }
    foreach ($ft in $feats) { $x = I $doc 'FeatureByName' (G $ft 'Name'); if (-not (I $x 'Select2' $true 4)) { throw "Feature could not be selected: $(G $ft 'Name')" } }
    $fm = G $doc 'FeatureManager'
    $p = I $fm 'FeatureCircularPattern4' $n ([double]$PI2) $false 'NULL' $false $true $false
    if (-not $p) { throw 'Multiple circular pattern failed' }
    return $p
}

function Close-All { try { [void](I $sw 'CloseAllDocuments' $true) } catch {} }

# ---------------- Features ----------------
function Revolve($doc, $sk, [bool]$thin = $false, [double]$thinMm = 0) {
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureRevolve2' $true $true $thin $false $false $false 0 0 ([double]$PI2) ([double]0) `
        $false $false ([double]0) ([double]0) 2 (M $thinMm) (M $thinMm) $true $false $true
    if (-not $f) { throw "Revolve failed ($(G $sk 'Name'))" }
    return $f
}

function Extrude-Mid($doc, $sk, [double]$depthMm) {
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureExtrusion3' $true $false $false 6 0 (M $depthMm) ([double]0) `
        $false $false $false $false ([double]0) ([double]0) $false $false $false $false `
        $true $true $true 0 ([double]0) $false
    if (-not $f) { throw "Extrude failed ($(G $sk 'Name'))" }
    return $f
}

function Add-XAxis($doc) {
    $pl = Get-Planes $doc
    Clear $doc; Sel $pl[0]; Sel $pl[1] $true
    [void](I $doc 'InsertAxis2' $true)
    $ax = I $doc 'FeatureByPositionReverse' 0
    if ((I $ax 'GetTypeName2') -ne 'RefAxis') { throw "Axis not created ($(I $ax 'GetTypeName2'))" }
    return $ax
}

function Add-OffsetPlane($doc, $baseFeat, [double]$offMm) {
    Clear $doc; Sel $baseFeat
    $fm = G $doc 'FeatureManager'
    $p = I $fm 'InsertRefPlane' 8 (M $offMm) 0 ([double]0) 0 ([double]0)
    if (-not $p) { throw 'Reference plane not created' }
    return (I $doc 'FeatureByPositionReverse' 0)
}

function Pattern-Circ($doc, $axisFeat, $feat, [int]$n) {
    [void](I $doc 'ForceRebuild3' $false)
    $axF = I $doc 'FeatureByName' (G $axisFeat 'Name')
    $fF = I $doc 'FeatureByName' (G $feat 'Name')
    Clear $doc
    $s1 = I $axF 'Select2' $true 1; $s2 = I $fF 'Select2' $true 4
    if (-not ($s1 -and $s2)) { throw "Pattern selection failed (axis=$s1, feature=$s2)" }
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureCircularPattern4' $n ([double]$PI2) $false 'NULL' $false $true $false
    if (-not $f) { throw "Circular pattern failed ($(G $feat 'Name'))" }
    return $f
}

# Axial hole(s): in the plane x = const at radius r, diameter d, mid-plane cut depth, n holes
function Axial-Holes($doc, $ax, [double]$x, [double]$r, [double]$d, [int]$n, [double]$depth) {
    $pl = Get-Planes $doc
    $plane = Add-OffsetPlane $doc $pl[2] $x
    Start-Sketch $doc $plane
    if ([Math]::Abs((Sk-Z $x $r 0)) -gt 0.01) { throw "Axial hole plane wrong (x=$x)" }
    $c = To-Sk $x $r 0
    $circ = I $script:SM 'CreateCircleByRadius' $c[0] $c[1] ([double]0) (M ($d / 2))
    if (-not $circ) { throw 'Circle could not be drawn' }
    $sk = End-Sketch $doc
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $cut = I $fm 'FeatureCut4' $true $false $false 6 0 (M $depth) ([double]0) $false $false $false $false `
        ([double]0) ([double]0) $false $false $false $false $false $true $true $false $false $false 0 ([double]0) $false $false
    if (-not $cut) { throw "Axial hole cut failed (x=$x, r=$r)" }
    if ($n -gt 1) { [void](Pattern-Circ $doc $ax $cut $n) }
    return $cut
}

# Tube (ri..ro) around the line p1 -> p2 in the meridional plane at angle deg (0 = +Y, increasing towards +Z; the first
# instance of Pattern-Circ is at 0 degrees); ri = 0 gives a solid rod. With $cut = $true the same volume is cut (angled hole).
# Note: Add-AnglePlane(Front Plane, X axis, a) contains the directions a and a+180 degrees (tested).
function Tube-Ang($doc, $ax, [double]$deg, [double[]]$p1, [double[]]$p2, [double]$ri, [double]$ro, [bool]$cut = $false) {
    $pl = Get-Planes $doc
    $phi = $deg * [Math]::PI / 180
    $ok = $false
    foreach ($a in @($deg, (180 - $deg))) {
        $a = (($a % 180) + 180) % 180
        $plane = if ([Math]::Abs($a) -lt 1e-6) { $pl[0] } else { Add-AnglePlane $doc $pl[0] $ax $a }
        Start-Sketch $doc $plane
        if ([Math]::Abs((Sk-Z 10 (20 * [Math]::Cos($phi)) (20 * [Math]::Sin($phi)))) -lt 0.01) { $ok = $true; break }
        [void](End-Sketch $doc)
    }
    if (-not $ok) { throw "Angled plane not found ($deg degrees)" }
    $c = [Math]::Cos($phi); $s = [Math]::Sin($phi)
    $dx = $p2[0] - $p1[0]; $dr = $p2[1] - $p1[1]; $L = [Math]::Sqrt($dx * $dx + $dr * $dr)
    $ux = $dx / $L; $ur = $dr / $L; $nx = -$ur; $nr = $ux
    $q = @(@(($p1[0] + $nx * $ri), ($p1[1] + $nr * $ri)), @(($p2[0] + $nx * $ri), ($p2[1] + $nr * $ri)),
           @(($p2[0] + $nx * $ro), ($p2[1] + $nr * $ro)), @(($p1[0] + $nx * $ro), ($p1[1] + $nr * $ro)))
    Add-Poly $doc @($q | ForEach-Object { , @($_[0], ($_[1] * $c), ($_[1] * $s)) })
    $a3 = To-Sk ($p1[0] - $ux) (($p1[1] - $ur) * $c) (($p1[1] - $ur) * $s)
    $b3 = To-Sk ($p2[0] + $ux) (($p2[1] + $ur) * $c) (($p2[1] + $ur) * $s)
    [void](I $script:SM 'CreateCenterLine' $a3[0] $a3[1] ([double]0) $b3[0] $b3[1] ([double]0))
    $sk = End-Sketch $doc
    Clear $doc; Sel $sk
    $fm = G $doc 'FeatureManager'
    $f = I $fm 'FeatureRevolve2' $true $true $false $cut $false $false 0 0 ([double]$PI2) ([double]0) `
        $false $false ([double]0) ([double]0) 0 ([double]0) ([double]0) $true $false $true
    if (-not $f) { throw "Angled tube/hole failed ($deg degrees)" }
    return $f
}

# ---------------- Ready-made shapes (all revolved on the Front Plane) ----------------
# Full revolve of a profile + axis line
function Rev-Profile($doc, $pts, [double[]]$axis, [bool]$thin = $false, [double]$t = 0, [bool]$closed = $true) {
    $pl = Get-Planes $doc
    Start-Sketch $doc $pl[0]
    Add-Poly $doc $pts $closed
    Add-CL $doc $axis[0] $axis[1] $axis[2] $axis[3]
    $sk = End-Sketch $doc
    return (Revolve $doc $sk $thin $t)
}
# Tube along X (axis y=yc), inner/outer radius
function Tube-X($doc, [double]$x1, [double]$x2, [double]$yc, [double]$ri, [double]$ro) {
    Rev-Profile $doc @(@($x1, ($yc + $ri)), @($x2, ($yc + $ri)), @($x2, ($yc + $ro)), @($x1, ($yc + $ro))) @(($x1 - 10), $yc, ($x2 + 10), $yc)
}
# Tube along Y (axis x=xc)
function Tube-Y($doc, [double]$y1, [double]$y2, [double]$xc, [double]$ri, [double]$ro) {
    Rev-Profile $doc @(@(($xc + $ri), $y1), @(($xc + $ro), $y1), @(($xc + $ro), $y2), @(($xc + $ri), $y2)) @($xc, ($y1 - 10), $xc, ($y2 + 10))
}
# Conical tube along X (wall thickness t)
function Cone-X($doc, [double]$x1, [double]$x2, [double]$yc, [double]$r1, [double]$r2, [double]$t) {
    Rev-Profile $doc @(@($x1, ($yc + $r1 - $t)), @($x2, ($yc + $r2 - $t)), @($x2, ($yc + $r2)), @($x1, ($yc + $r1))) @(($x1 - 10), $yc, ($x2 + 10), $yc)
}
# Hollow sphere (elbow joint)
function Sphere-Hollow($doc, [double]$xc, [double]$yc, [double]$ro, [double]$ri) {
    $outer = Arc-Pts $xc $yc $ro 0 180 24
    $inner = Arc-Pts $xc $yc $ri 180 0 24
    Rev-Profile $doc ($outer + $inner) @(($xc - $ro - 10), $yc, ($xc + $ro + 10), $yc)
}

# ---------------- Material / report / save ----------------
function Set-Mat($doc, [string]$mat) {
    try {
        $cm = G $doc 'ConfigurationManager'; $cfg = G (G $cm 'ActiveConfiguration') 'Name'
        I $doc 'SetMaterialPropertyName2' $cfg 'SOLIDWORKS Materials' $mat | Out-Null
        Log "  material: $mat"
    } catch { Log "  material could not be assigned ($mat): $($_.Exception.Message)" }
}

function Report-Part($doc, [string]$name) {
    [void](I $doc 'ForceRebuild3' $false)
    $bodies = I $doc 'GetBodies2' 0 $true
    $nb = if ($bodies) { @($bodies).Count } else { 0 }
    $box = I $doc 'GetPartBox' $true
    $bb = if ($box) { 'X {0:N1}..{1:N1} | Y {2:N1}..{3:N1} | Z {4:N1}..{5:N1} mm' -f ($box[0]*1000), ($box[3]*1000), ($box[1]*1000), ($box[4]*1000), ($box[2]*1000), ($box[5]*1000) } else { '?' }
    $mass = '?'
    try { $mp = I (G $doc 'Extension') 'CreateMassProperty'; if ($mp) { $mass = '{0:N3} kg' -f (G $mp 'Mass') } } catch {}
    Log "  $name -> bodies: $nb | $bb | mass: $mass"
}

function Save-Part($doc, [string]$name) {
    $path = Join-Path $script:OutDir "$name.SLDPRT"
    if (Test-Path $path) { Remove-Item $path -Force }
    $err = I $doc 'SaveAs3' $path 0 1
    if (-not (Test-Path $path)) { throw "Could not be saved: $path (code $err)" }
    Log "  saved: $name.SLDPRT"
    return $path
}

# ---------------- Part + assembly runners ----------------
# $Parts: [ordered] name -> scriptblock (returns the new document)
function Build-Parts($Parts, [string[]]$Only) {
    $Saved = [ordered]@{}
    foreach ($name in $Parts.Keys) {
        $existing = Join-Path $script:OutDir "$name.SLDPRT"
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
            Log "  ERROR: $($_.Exception.Message)"
            if ($_.Exception.InnerException) { Log "  inner error: $($_.Exception.InnerException.Message)" }
            Log "  line: $($_.InvocationInfo.ScriptLineNumber)"
        }
    }
    return $Saved
}

# All parts are modelled in the same coordinate system, so they are placed with the identity transform and fixed
function Build-Assembly($Saved, [string]$asmName) {
    Log "-- Assembly"
    try {
        foreach ($p in $Saved.Values) { [void](I $sw 'OpenDoc' $p 1) }   # parts must be open in memory
        $asm = I $sw 'NewDocument' $AsmTpl 0 ([double]0) ([double]0)
        if (-not $asm) { throw 'Assembly document not created' }
        $ident = I $math 'CreateTransform' ([double[]]@(1,0,0, 0,1,0, 0,0,1, 0,0,0, 1, 0,0,0))
        foreach ($k in $Saved.Keys) {
            $c = I $asm 'AddComponent5' $Saved[$k] 0 '' $false '' ([double]0) ([double]0) ([double]0)
            if (-not $c) { Log "  component could not be added: $k"; continue }
            S $c 'Transform2' $ident
            Clear $asm
            try { [void](I $c 'Select2' $false 0); [void](I $asm 'FixComponent') } catch { Log "  could not be fixed: $k" }
            Log "  added + fixed: $(G $c 'Name2')"
        }
        Clear $asm
        [void](I $asm 'ForceRebuild3' $false)
        [void](I $asm 'ShowNamedView2' '' 7); [void](I $asm 'ViewZoomtofit2')
        $apath = Join-Path $script:OutDir "$asmName.SLDASM"
        if (Test-Path $apath) { Remove-Item $apath -Force }
        [void](I $asm 'SaveAs3' $apath 0 1)
        if (Test-Path $apath) { Log "  assembly saved: $asmName.SLDASM" } else { Log "  ERROR: assembly could not be saved" }
        try { $mp = I (G $asm 'Extension') 'CreateMassProperty'; if ($mp) { Log ('  total mass: {0:N3} kg' -f (G $mp 'Mass')) } } catch {}
        return $asm
    } catch {
        Log "  ERROR (assembly): $($_.Exception.Message)"
        if ($_.Exception.InnerException) { Log "  inner error: $($_.Exception.InnerException.Message)" }
        Log "  line: $($_.InvocationInfo.ScriptLineNumber)"
    }
}

# Interference check + isometric images ($views: file name -> part names to hide)
function Check-Assembly($asm, $views) {
    $idm = G $asm 'InterferenceDetectionManager'
    S $idm 'TreatCoincidenceAsInterference' $false
    S $idm 'IncludeMultibodyPartInterferences' $false
    $ints = I $idm 'GetInterferences'
    $n = 0
    foreach ($x in @($ints)) {
        if (-not $x) { continue }; $n++
        $cn = @(G $x 'Components') | ForEach-Object { G $_ 'Name2' }
        Log ("  interference: {0}  volume: {1:N2} mm3" -f ($cn -join ' <-> '), ((G $x 'Volume') * 1e9))
    }
    Log "  interference count: $n"
    [void](I $idm 'Done')

    $comps = @(I $asm 'GetComponents' $true)
    foreach ($file in $views.Keys) {
        $hide = @($views[$file])
        foreach ($c in $comps) { $nm = (G $c 'Name2') -replace '-\d+$', ''; S $c 'Visible' $(if ($hide -contains $nm) { 0 } else { 1 }) }
        [void](I $asm 'GraphicsRedraw2')
        [void](I $asm 'ShowNamedView2' '' 7); [void](I $asm 'ViewZoomtofit2')
        $p = Join-Path $script:OutDir $file
        if (Test-Path $p) { Remove-Item $p -Force }
        [void](I $asm 'SaveAs3' $p 0 1)
        Log ("  image: {0} {1}" -f $file, $(if (Test-Path $p) { 'OK' } else { 'MISSING' }))
    }
    foreach ($c in $comps) { S $c 'Visible' 1 }
    [void](I $asm 'ShowNamedView2' '' 7); [void](I $asm 'ViewZoomtofit2')
    try { [void](I $asm 'Save2' $true) } catch {}
}
