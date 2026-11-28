# Simple turbojet (model jet, 100 N) - v2..v4 layout model, geometry corrected with the meanline results -> cad_v2\
# (the manufacturing model is build_turbojet_v5.ps1 -> cad_v5\)
# Usage (SolidWorks running):
#   powershell -ExecutionPolicy Bypass -File build_turbojet.ps1 [-Only Turbine,NGV_Stator] [-SkipAssembly]
#
# v1 -> v2..v4 CHANGES (meanline.py and CFD findings)
#   Impeller exit width b2       2.0 mm  -> 5.5 mm  (the impeller exit choked at 2 mm)
#   Impeller blades              12      -> 12 main + 12 splitter blades (slip factor 0.835 -> 0.918)
#   Casing (impeller shroud)     follows the blade tip with 0.4 mm clearance everywhere (after the hex RANS study)
#   Diffuser                     front wall x=35.1, rear wall x=41.5 (width 6.4 mm)
#   NGV                          flat plate -> cambered, inlet 0 deg, exit 66 deg (flow 64.1 + 2 deviation)
#   Turbine blades               27 flat plates, cx 5 mm -> 40 cambered blades, cx 7.6 mm
#   Turbine disc                 r=20 rim along x 186.5-196 to carry the blade roots
#   Twist                        NGV and turbine blades lofted from hub/mid/tip sections
param([string[]]$Only = @(), [switch]$SkipAssembly)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
Init-Log (Join-Path $PSScriptRoot 'cad_v2')
Close-All

$Steel4340 = 'AISI 4340 ' + [char]0x00C7 + 'elik, normalize'
$Parts = [ordered]@{}

$Parts['Shaft'] = {
    $d = New-PartDoc
    # v4: stepped tube shaft (rotordynamics.py): O8 journals (608 bearings), O20/O14 tube between the bearings x 56-172
    # -> bending critical > 125 %; with O-ring mounts the rigid-body criticals are at 14-21 % (below idle)
    [void](Rev-Profile $d @(@(10,0), @(56,0), @(56,7), @(172,7), @(172,0), @(197,0), @(197,4), @(175,4), @(175,6),
                            @(172,10), @(56,10), @(53,6), @(53,4), @(10,4)) @(0,0,240,0))
    Set-Mat $d $Steel4340
    return $d
}

# Bearings: 2 x 608 hybrid ceramic (O8 x O22 x 7), front x 45.5-52.5, rear x 176-183 (envelope model)
$Parts['Bearings'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(45.5,4), @(52.5,4), @(52.5,11), @(45.5,11)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(176,4), @(183,4), @(183,11), @(176,11)) @(0,0,240,0))
    Set-Mat $d $Steel4340   # in reality 52100 rings + Si3N4 balls
    return $d
}

# Blade tip (shroud side) meridional line: inlet r=23.4, exit x 35.5-41 at r=33 (b2 = 5.5 mm)
$script:Tip = @(@(18,23.4), @(24,23.6), @(28,24.5), @(31,26.2), @(33.3,28.8), @(34.8,31.5), @(35.5,33))
$script:Root = @(@(41,33), @(39,24.5), @(36,17.5), @(32,12.5), @(26,9))   # embedded 0.5 mm into the hub

$Parts['Compressor_Impeller'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(18,4), @(18,8), @(26,9.5), @(32,13), @(36,18), @(39,25), @(41,33), @(45,33), @(45,4)) @(0,0,60,0))
    # main blades (12): straight radial part for x >= 27.5
    Start-Sketch $d $pl[0]
    Add-Poly $d (@(@(27.5,9.875), @(27.5,24.27)) + ($script:Tip | Where-Object { $_[0] -ge 28 }) + $script:Root[0..3])
    $sk = End-Sketch $d; $blade = Extrude-Mid $d $sk 1.2
    # inducer (x 18-28): cambered with radial elements, theta(x) = 0.242*(1-(x-18)/10)^3 rad
    # inlet blade angle tan(beta) = r*|dtheta/dx| -> tip (r 23.4) 59.5 deg, hub (r 7.5) 28.6 deg = meanline flow angles
    $secs = @()
    foreach ($x in 18, 20, 22, 24, 26, 28) {
        $th = 0.242 * [Math]::Pow(1 - ($x - 18) / 10.0, 3)
        $rt = if ($x -le 24) { 23.4 + ($x - 18) * 0.2 / 6 } else { 23.6 + ($x - 24) * 0.225 }
        $rr = if ($x -le 26) { 7.5 + ($x - 18) * 1.5 / 8 } else { 9 + ($x - 26) * 3.5 / 6 }
        $c = [Math]::Cos($th); $s = [Math]::Sin($th); $h = 0.6
        $pts = @(@($x, ($rr * $c - $h * $s), ($rr * $s + $h * $c)), @($x, ($rt * $c - $h * $s), ($rt * $s + $h * $c)),
                 @($x, ($rt * $c + $h * $s), ($rt * $s - $h * $c)), @($x, ($rr * $c + $h * $s), ($rr * $s - $h * $c)))
        $secs += , @($x, $pts)
    }
    $ind = Loft-Sections $d $pl[2] $secs
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 12)
    [void](Pattern-Circ $d $ax $ind 12)
    # splitter blades (12): start at x=30, exactly between the main blades (15 deg)
    $spl = @(@(30,11.4), @(30,25.6)) + ($script:Tip | Where-Object { $_[0] -gt 30 }) + $script:Root[0..3]
    $plane = Add-AnglePlane $d $pl[0] $ax 15
    Start-Sketch $d $plane
    $c = [Math]::Cos(15 * [Math]::PI / 180); $s = [Math]::Sin(15 * [Math]::PI / 180)
    $sign = 1; if ([Math]::Abs((Sk-Z 30 (25 * $c) (25 * $s))) -gt 0.01) { $sign = -1 }
    if ([Math]::Abs((Sk-Z 30 (25 * $c) (-25 * $s))) -gt 0.01 -and $sign -lt 0) { throw 'Splitter plane direction not found' }
    Add-Poly $d @($spl | ForEach-Object { , @($_[0], ($_[1] * $c), ($sign * $_[1] * $s)) })
    $sk2 = End-Sketch $d; $split = Extrude-Mid $d $sk2 1.0
    [void](Pattern-Circ $d $ax $split 12)
    Set-Mat $d '7075-T6 (SN)'
    return $d
}

# Casing: thin wall (2 mm, mid-plane). Mid-line = blade tip line offset 1.4 mm outwards -> 0.4 mm to the blade tip
# (RANS: with the original 0.5-1.1 mm gap eta_c ~0.69); diffuser front wall inner face x=35.1
$Parts['Casing'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(0,30), @(8,26.5), @(17.95,24.8), @(23.82,24.99), @(27.49,25.82), @(30.11,27.3),
                            @(32.15,29.61), @(33.55,32.14), @(34.1,33.31), @(34.1,48), @(46,55), @(175,55), @(184,33.5), @(205,33.5),
                            @(235,25.5)) @(0,0,240,0) $true 2.0 $false)
    Set-Mat $d 'AISI 304'
    return $d
}

# Shaft tunnel + rear diffuser wall (front face x=41.5)
$Parts['Shaft_Tunnel'] = {
    $d = New-PartDoc
    # v4: tunnel with bearing seats - front seat x 45.5-53 (O22), rear seat x 176-183 (O22), O23 bore between (tube shaft O20)
    [void](Rev-Profile $d @(@(41.5,35), @(41.5,46), @(49,46), @(49,15), @(55,13.5), @(183,13.5), @(183,11), @(176,11),
                            @(176,11.5), @(53,11.5), @(53,11), @(45.5,11), @(45.5,13), @(47,13), @(47,44), @(43.5,44),
                            @(43.5,35)) @(0,0,240,0))
    # vaned diffuser - 17 vanes, r 35.5 -> 45, flow angle (from radial) 72.7 -> 55 deg (meanline.py)
    $pl = Get-Planes $d
    # vanes x 35.15 .. 41.55 (width 6.4, mid 38.35); casing inner face at x=35.1
    $plane = Add-OffsetPlane $d $pl[2] 38.35
    Start-Sketch $d $plane
    if ([Math]::Abs((Sk-Z 38.35 40 0)) -gt 0.01) { throw 'Diffuser plane in the wrong position' }
    Add-Poly $d (DiffVane-Pts 38.35 35.5 45.0 72.7 55.0 1.0)
    $sk = End-Sketch $d; $vane = Extrude-Mid $d $sk 6.4
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 17)
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

$Parts['Combustor'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(179.3,31.6), @(166,46), @(70,46), @(60,38), @(60,24), @(70,16), @(166,16), @(179.3,18.9)) `
        @(0,0,240,0) $true 1.2 $false)
    # combustor.py preliminary design (liner r 16-46 at that stage) - vaporiser sticks and liner holes
    $ax = Add-XAxis $d
    # 6 vaporiser sticks (bore O3, OD O4); 6-fold pattern >= 20 % from the turbine blade modes (campbell.py)
    $stick = Tube-X $d 57 95 31 1.5 2.0
    [void](Pattern-Circ $d $ax $stick 6)
    # hole rows of the v4 layout: (x, outer d, outer n, inner d, inner n)
    foreach ($h in @(@(74, 6.82, 6, 4.02, 6), @(100, 6.82, 6, 4.02, 6), @(135, 11.82, 6, 6.97, 6))) {
        [void](Radial-Holes $d $ax $h[0] 46 $h[1] $h[2])
        [void](Radial-Holes $d $ax $h[0] 16 $h[3] $h[4])
    }
    Set-Mat $d 'AISI 304'   # production: Hastelloy X / Inconel 600 liner sheet (not in the library)
    return $d
}

# NGV: 23 cambered vanes, inlet 0 deg -> exit 66.3 deg (first NGV; replaced in v5 by an 8 mm chord twisted NGV)
$Parts['NGV_Stator'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(180,18.4), @(186,18.4), @(186,19.5), @(180,19.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(180,31.0), @(186,31.0), @(186,32.2), @(180,32.2)) @(0,0,240,0))
    # v4: constant nozzle angle - exit angle 66.3 deg along the whole span (flow 64.3 + 2 deviation)
    # (v2-v3 free vortex 71.9/66.1/60.8; hub reaction -0.35 and loss Y=0.73 -> cascade.py)
    $vane = Loft-Blade $d @(@(19.0, 0, 66.3), @(25.25, 0, 66.3), @(31.5, 0, 66.3)) 180.4 5.2 0.8
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 23)
    Set-Mat $d 'AISI 304'
    return $d
}

# Turbine: disc + 40 cambered blades (r 19.3-31.9)
$Parts['Turbine'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    # disc: thickened hub (hub boss) x 183.5-197.5, r <= 10 (thermal + centrifugal FEA: the bore was at 590 MPa before)
    [void](Rev-Profile $d @(@(183.5,4), @(183.5,10), @(186.5,13), @(186.5,18), @(187,20), @(195.5,20), @(196,18),
                            @(196,13), @(197.5,10), @(197.5,4)) @(0,0,240,0))
    # FINAL (constant swirl, 103 470 rpm): inlet 46.1 / 37.3 / 21.0, exit -51.7 / -57.7 / -64.9 deg (hub / mid / tip)
    # hub = v4 section (Y 0.153; v5 with -47.7 gave Y 0.252 and Mach 1.30), tip = v5 section (angle on target, Y 0.074)
    # production model: spline blade sections (smooth loft surfaces) + R0.5 root fillet
    $blade = Loft-Blade $d @(@(19.0, 46.1, -51.7), @(25.6, 37.3, -57.7), @(31.9, 21.0, -64.9)) 187.4 7.6 1.0 $true
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 40)
    foreach ($rf in 0.5, 0.4, 0.3) {
        try { [void](Root-Fillet-Body $d 20.0 $rf); break } catch { Log "  root fillet R$rf failed: $($_.Exception.Message)" }
    }
    Set-Mat $d 'AISI 304'   # production material: Inconel 713C (cast blisk) - not in the library
    return $d
}

$Parts['Tail_Cone'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(198,0), @(198,19), @(235,10), @(240,0)) @(0,0,250,0))
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(203,16), @(209,15), @(209,31), @(203,31.6))
    $sk = End-Sketch $d; $strut = Extrude-Mid $d $sk 1.5
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $strut 3)
    Set-Mat $d 'AISI 304'
    return $d
}

Log "==== Turbojet v4 layout model started ===="
$Saved = Build-Parts $Parts $Only
if (-not $SkipAssembly) {
    $asm = Build-Assembly $Saved 'Turbojet_Assembly_v4'
    if ($asm) {
        Check-Assembly $asm ([ordered]@{
            'v4_1_outside.png'       = @()
            'v4_2_casing_hidden.png' = @('Casing')
            'v4_3_rotor.png'         = @('Casing', 'Combustor', 'Shaft_Tunnel', 'Tail_Cone')
        })
    }
}
Log "==== Done ===="
