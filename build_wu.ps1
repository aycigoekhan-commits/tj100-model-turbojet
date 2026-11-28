# Power Jets WU (Whittle Unit), first model, 1937 - representative reconstruction model -> cad_wu\
# Usage (SolidWorks running):
#   powershell -ExecutionPolicy Bypass -File build_wu.ps1 [-Only WU_Shaft,WU_Turbine] [-SkipAssembly]
#
# DIMENSION TABLE (mm)                    VALUE        SOURCE
#   Compressor impeller diameter          482.6        Source: 19 in, double-sided, Hiduminium RR56
#   Impeller vane count                   30 / side    Source (secondary): 30 vanes
#   Width on the compressor side          ~1143        Source: ~45 in (met with a volute OD of 1144)
#   Turbine tip diameter                  400          Source (design data): 15.75 in; the specification says 14 in
#   Turbine blade count                   66           Source: 66 blades, single-stage axial, no NGV
#   Turbine blade profile                 CALCULATED   meanline.py: cambered impulse blade +54.8/-57 deg, cx 38
#   Length (excluding jet pipe)           ~1707        Source: ~67.2 in (turbine exit at ~1420; jet pipe 1420-2000)
#   Eye (inducer) diameter 260 / hub 150  ESTIMATE     11.7 kg/s, two sides, ~150 m/s axial velocity
#   Turbine blade height 68 (r 134-202)   ESTIMATE     continuity, Va ~250 m/s
#   Nozzle exit diameter 265              CALCULATED   wu_cycle.py: A5 ~ 532 cm2
#   Spiral duct D260, combustor D420      ESTIMATE     from mass flow and ~60 m/s velocity
#   Layout (combustor on top, parallel to the engine axis, volute at the turbine inlet) REPRESENTATIVE
param([string[]]$Only = @(), [switch]$SkipAssembly)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
Init-Log (Join-Path $PSScriptRoot 'cad_wu')
Close-All

$Parts = [ordered]@{}

# Main shaft: from the compressor hub to the turbine disc (D80)
$Parts['WU_Shaft'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(255,0), @(1405,0), @(1405,40), @(255,40)) @(0,0,2100,0))
    Set-Mat $d ('AISI 4340 ' + [char]0x00C7 + 'elik, normalize')
    return $d
}

# Double-sided radial compressor impeller: D482.6, 30 vanes on each face
$Parts['WU_Compressor_Impeller'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(255,40), @(255,75), @(275,90), @(295,120), @(312,170), @(322,241), @(338,241),
                              @(348,170), @(365,120), @(385,90), @(405,75), @(405,40)) @(0,0,700,0))
    Start-Sketch $d $pl[0]
    # front-face vane (meridional profile)
    Add-Poly $d @(@(255,76), @(255,130), @(270,133), @(285,145), @(298,170), @(306,205), @(310,241.3),
                  @(324,241.3), @(315,170), @(298,120), @(278,90), @(258,75))
    # rear-face vane (mirror x' = 660 - x)
    Add-Poly $d @(@(405,76), @(405,130), @(390,133), @(375,145), @(362,170), @(354,205), @(350,241.3),
                  @(336,241.3), @(345,170), @(362,120), @(382,90), @(402,75))
    $sk = End-Sketch $d; $vanes = Extrude-Mid $d $sk 5.0
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vanes 30)
    Set-Mat $d '7075-T6 (SN)'   # in reality Hiduminium RR56 (not in the library)
    return $d
}

# Nose / front bearing cover
$Parts['WU_Nose'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(120,0), @(254,0), @(254,72), @(200,62), @(150,38)) @(0,0,300,0))
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

# Compressor casing: front/rear intakes, vaneless diffuser walls and toroidal volute (5 mm sheet)
$Parts['WU_Compressor_Casing'] = {
    $d = New-PartDoc
    $front = @(@(150,172), @(200,143), @(253,135), @(268,138), @(282,150), @(295,175), @(302,210), @(305,245), @(305,391.5))
    $volute = Arc-Pts 330 480 92 (-105.77) (-434.23) 40
    $volute = $volute[1..($volute.Count - 2)]
    $rear = @(@(355,391.5), @(355,245), @(358,210), @(365,175), @(378,150), @(392,138), @(407,135), @(460,143), @(510,172))
    [void](Rev-Profile $d ($front + $volute + $rear) @(0,0,700,0) $true 5.0 $false)
    Set-Mat $d 'AISI 304'
    return $d
}

# Bearing tunnel (shaft housing between compressor and turbine)
$Parts['WU_Bearing_Tunnel'] = {
    $d = New-PartDoc
    [void](Tube-X $d 420 1305 0 55 65)
    Set-Mat $d 'AISI 304'
    return $d
}

# Single large spiral duct: up from the volute, elbow, into the combustor
$Parts['WU_Spiral_Duct'] = {
    $d = New-PartDoc
    [void](Tube-Y $d 576 750 330 125 130)
    [void](Sphere-Hollow $d 330 750 130 125)
    [void](Tube-X $d 330 600 750 125 130)
    Set-Mat $d 'AISI 304'
    return $d
}

# Straight-flow single combustor (D420) + exit elbow + pipe down to the turbine volute
$Parts['WU_Combustor'] = {
    $d = New-PartDoc
    [void](Cone-X $d 600 680 750 130 210 5)
    [void](Tube-X $d 680 1180 750 205 210)
    [void](Cone-X $d 1180 1260 750 210 130 5)
    [void](Tube-X $d 1260 1335 750 125 130)
    [void](Sphere-Hollow $d 1335 750 130 125)
    [void](Tube-Y $d 423 750 1335 125 130)
    Set-Mat $d 'AISI 304'
    return $d
}

# Turbine inlet volute (no NGV - swirl from the volute), front/rear walls, turbine shroud
$Parts['WU_Turbine_Volute'] = {
    $d = New-PartDoc
    $outer = Arc-Pts 1335 320 100 0 360 40; $outer = $outer[0..($outer.Count - 2)]
    $inner = Arc-Pts 1335 320 95 0 360 40;  $inner = $inner[0..($inner.Count - 2)]
    $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d $outer; Add-Poly $d $inner
    Add-AxisLine $d 0 2100
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    [void](Rev-Profile $d @(@(1312.5,135), @(1317.5,135), @(1317.5,228), @(1312.5,228)) @(0,0,2100,0))   # front wall
    [void](Rev-Profile $d @(@(1352.5,203), @(1357.5,203), @(1357.5,228), @(1352.5,228)) @(0,0,2100,0))   # rear wall
    [void](Tube-X $d 1355 1420 0 203 208)                                                                 # turbine shroud
    Set-Mat $d 'AISI 304'
    return $d
}

# Single-stage axial turbine: tip D400, 66 blades
$Parts['WU_Turbine'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(1338,40), @(1338,90), @(1350,135), @(1390,135), @(1400,90), @(1400,40)) @(0,0,2100,0))
    # cambered impulse blade - meanline.py: inlet +54.8 deg, exit -54.5 deg (+~2.5 deviation), cx 38 (Zweifel ~0.8)
    # twisted (free vortex): inlet 67.5 / 54.8 / 33.4, exit -50.7 / -57 / -61.9 deg (hub / mid / tip)
    $blade = Loft-Blade $d @(@(134, 67.5, -50.7), @(167.5, 54.8, -57), @(201.5, 33.4, -61.9)) 1352 38 4.0
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 66)
    Set-Mat $d 'AISI 304'   # in reality Firth-Vickers Stayblade
    return $d
}

# Jet pipe + convergent nozzle + tail cone and 3 struts
$Parts['WU_Exhaust'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Tube-X $d 1420 1900 0 203 208)
    [void](Cone-X $d 1900 2000 0 208 135 5)
    [void](Rev-Profile $d @(@(1410,0), @(1410,130), @(1650,20), @(1660,0)) @(0,0,2100,0))
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(1450,105), @(1480,100), @(1480,205), @(1450,205))
    $sk = End-Sketch $d; $strut = Extrude-Mid $d $sk 6
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $strut 3)
    Set-Mat $d 'AISI 304'
    return $d
}

Log "==== Whittle WU modelling started ===="
$Saved = Build-Parts $Parts $Only
if (-not $SkipAssembly) {
    $asm = Build-Assembly $Saved 'Whittle_WU_Assembly'
    if ($asm) {
        Check-Assembly $asm ([ordered]@{
            'wu_1_outside.png'  = @()
            'wu_2_inside.png'   = @('WU_Compressor_Casing', 'WU_Turbine_Volute', 'WU_Exhaust')
            'wu_3_rotor.png'    = @('WU_Compressor_Casing', 'WU_Turbine_Volute', 'WU_Exhaust', 'WU_Spiral_Duct', 'WU_Combustor', 'WU_Bearing_Tunnel', 'WU_Nose')
        })
    }
}
Log "==== Done ===="
