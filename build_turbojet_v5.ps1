# Model jet v5 - MANUFACTURING MODEL (closes the blocking findings B1-B8 and major findings M1-M6 of design_review.html)
#   B1 one-piece casing -> Compressor_Cover (machined Al) + Outer_Casing (0.8 mm 321 sheet) + Nozzle
#   B2 load path: diffuser arms radially screwed to cover + casing, tunnel flange to diffuser (4xM3), NGV to tunnel (4xM2.5),
#      casing to NGV (6xM2.5), nozzle to NGV shroud ring (6xM2.5), combustor slip-fitted to the NGV + 3 radial pins
#   B3 rotor stack: spinner nut (M8x0.75) -> impeller -> shim -> front bearing -> shaft shoulder;
#      rear nut -> turbine -> spacer -> rear bearing -> shaft shoulder (friction torque transmission)
#   B4 impeller hub boss x 45 -> 50; front bearing moved 5 mm aft (x 50.5-57.5)
#   B5 bearing seats: O22.1, two O-ring grooves each, circlip grooves, rear wave spring (preload)
#   B6 fuel manifold + 6 needles, oil lines (front/rear bearing), glow plug, EGT port, mounting flange
#   B8 front shim: the impeller tip clearance of 0.40 mm is set with this shim at assembly
#   M1 NGV + turbine shroud ring (Inconel), M2 stainless tunnel, M5 liner cooling holes
param([string[]]$Only = @(), [switch]$SkipAssembly)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
Init-Log (Join-Path $PSScriptRoot 'cad_v5')
Close-All

# SolidWorks material names of the (Turkish-language) installation, built from character codes to keep this file ASCII
$Steel4340 = 'AISI 4340 ' + [char]0x00C7 + 'elik, normalize'
$M321 = 'AISI 321 Tavl' + [char]0x0131 + ' Paslanmaz ' + [char]0x00C7 + 'elik (SS)'
$Parts = [ordered]@{}

# ------------------------------------------------------------------ ROTOR
# Shaft: 4340, welded three-piece (O20/O14 tube + two end stubs, EB welds x~60 and x~173), Q&T + journal grinding
#   front thread M8x0.75 x 4-15, rear thread M8x0.75 x 199-206; shoulders x = 57.5 (front bearing) and 176 (rear bearing)
$Parts['Shaft'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(4,0), @(60.5,0), @(60.5,7), @(172,7), @(172,0), @(206,0), @(206,4), @(176,4), @(176,6.5),
                            @(175,6.5), @(172,10), @(60.5,10), @(57.5,6.5), @(57.5,4), @(4,4)) @(0,0,240,0))
    Set-Mat $d $Steel4340
    return $d
}

$Parts['Spinner_Nut'] = {   # blind M8x0.75 nut + spinner; the nose takes the starter cone
    $d = New-PartDoc
    # blunt nose (x 0.5) so that the O8 blind bore (x 3.5-18) stays inside the cone (the first profile intersected itself)
    [void](Rev-Profile $d @(@(0.5,0), @(0.5,2.5), @(5,6), @(12,7.8), @(18,7.8), @(18,4), @(3.5,4), @(3.5,0)) @(-5,0,30,0))
    Set-Mat $d $Steel4340
    return $d
}

$Parts['Rear_Nut'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(197.5,4), @(203.5,4), @(203.5,6.5), @(197.5,6.5)) @(190,0,210,0))
    Set-Mat $d $Steel4340
    return $d
}

$Parts['Front_Shim'] = {   # nominal 0.50 mm; 0.30-0.70 mm set, selected for a tip clearance of 0.40 +/- 0.03 mm
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(50,4), @(50.5,4), @(50.5,6.5), @(50,6.5)) @(40,0,60,0))
    Set-Mat $d $Steel4340
    return $d
}

$Parts['Rear_Spacer'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(183,4), @(183.5,4), @(183.5,6.5), @(183,6.5)) @(175,0,190,0))
    Set-Mat $d $Steel4340
    return $d
}

# 2 x 608 hybrid ceramic angular contact (O8 x O22 x 7), back to back; front x 50.5-57.5, rear x 176-183
$Parts['Bearings'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(50.5,4), @(57.5,4), @(57.5,11), @(50.5,11)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(176,4), @(183,4), @(183,11), @(176,11)) @(0,0,240,0))
    Set-Mat $d $Steel4340
    return $d
}

# DIN 472 - 22 internal circlips (front: ahead of the bearing, carries the axial thrust; rear: spring abutment) + wave spring (20 N preload)
$Parts['Circlips_Spring'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(49.5,9.5), @(50.5,9.5), @(50.5,11.5), @(49.5,11.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(174,9.5), @(175,9.5), @(175,11.5), @(174,11.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(175,8.5), @(176,8.5), @(176,11.0), @(175,11.0)) @(0,0,240,0))
    Set-Mat $d $Steel4340
    return $d
}

$script:Tip = @(@(18,23.4), @(24,23.6), @(28,24.5), @(31,26.2), @(33.3,28.8), @(34.8,31.5), @(35.5,33))
$script:Root = @(@(41,33), @(39,24.5), @(36,17.5), @(32,12.5), @(26,9))

# Impeller: v5 - hub boss x 45 -> 50 (bore stress), the front face bears on the spinner nut
$Parts['Compressor_Impeller'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(18,4), @(18,8), @(26,9.5), @(32,13), @(36,18), @(39,25), @(41,33), @(45,33), @(45,14),
                            @(49.5,9), @(50,9), @(50,4)) @(0,0,60,0))
    Start-Sketch $d $pl[0]
    Add-Poly $d (@(@(27.5,9.875), @(27.5,24.27)) + ($script:Tip | Where-Object { $_[0] -ge 28 }) + $script:Root[0..3])
    $sk = End-Sketch $d; $blade = Extrude-Mid $d $sk 1.2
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
    $spl = @(@(30,11.4), @(30,25.6)) + ($script:Tip | Where-Object { $_[0] -gt 30 }) + $script:Root[0..3]
    $plane = Add-AnglePlane $d $pl[0] $ax 15
    Start-Sketch $d $plane
    $c = [Math]::Cos(15 * [Math]::PI / 180); $s = [Math]::Sin(15 * [Math]::PI / 180)
    $sign = 1; if ([Math]::Abs((Sk-Z 30 (25 * $c) (25 * $s))) -gt 0.01) { $sign = -1 }
    Add-Poly $d @($spl | ForEach-Object { , @($_[0], ($_[1] * $c), ($sign * $_[1] * $s)) })
    $sk2 = End-Sketch $d; $split = Extrude-Mid $d $sk2 1.0
    [void](Pattern-Circ $d $ax $split 12)
    Set-Mat $d '7075-T6 (SN)'
    return $d
}

$Parts['Turbine'] = {   # unchanged (final v4 geometry); production: Inconel 713C casting + HIP (or 5-axis 718)
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(183.5,4), @(183.5,10), @(186.5,13), @(186.5,18), @(187,20), @(195.5,20), @(196,18),
                            @(196,13), @(197.5,10), @(197.5,4)) @(0,0,240,0))
    $blade = Loft-Blade $d @(@(19.0, 46.1, -51.7), @(25.6, 37.3, -57.7), @(31.9, 21.0, -64.9)) 187.4 7.6 1.0 $true
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 40)
    foreach ($rf in 0.5, 0.4, 0.3) {
        try { [void](Root-Fillet-Body $d 20.0 $rf); break } catch { Log "  root fillet R$rf failed: $($_.Exception.Message)" }
    }
    Set-Mat $d 'AISI 304'
    return $d
}

# ------------------------------------------------------------------ STATOR
# Compressor cover: machined 6061-T6. Intake + mounting flange (4xM3, r 36), shroud contour (0.40 mm to the blade tip),
# diffuser front wall (inner face x 35.1), turning duct and rear sleeve (x 32.1-50, OD 109.2 = outer casing bore)
$Parts['Compressor_Cover'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(-0.4,29.08), @(7.71,25.53), @(17.88,23.80), @(23.95,23.99), @(27.85,24.88), @(30.75,26.51),
                            @(32.97,29.03), @(34.44,31.68), @(35.10,33.09), @(35.10,47.5), @(40,51.6), @(50,51.6),
                            @(50,54.6), @(32.10,54.6), @(32.10,33.76), @(31.77,33.05), @(30.51,30.77), @(28.83,28.88),
                            @(26.76,27.71), @(23.56,26.98), @(18.09,26.81), @(8.58,28.43), @(6,29.56), @(6,40),
                            @(-0.4,40)) @(-10,0,60,0))
    $ax = Add-XAxis $d
    [void](Axial-Holes $d $ax 2.8 36 2.5 4 6.4)              # mounting flange, M3 tap drill
    [void](Radial-Holes $d $ax 48.25 53.1 3.2 4 3.2)         # casing/diffuser screws (M3), clearance through the sleeve
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

# Diffuser: 6061-T6. Rear wall plate + 17 vanes (r 35.5-45, 72.7 -> 55 degrees, width 6.45) + 4 arms
$Parts['Diffuser'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(41.5,35), @(41.5,45.5), @(49,45.5), @(49,13.7), @(46,13.7), @(46,43.5), @(43.5,43.5),
                            @(43.5,35)) @(0,0,240,0))
    # vanes x 35.10-41.55: the vane tips bear on the cover front wall (axial datum of the cover, B8)
    $plane = Add-OffsetPlane $d $pl[2] 38.325
    Start-Sketch $d $plane
    if ([Math]::Abs((Sk-Z 38.325 40 0)) -gt 0.01) { throw 'Diffuser plane in the wrong position' }
    Add-Poly $d (DiffVane-Pts 38.325 35.5 45.0 72.7 55.0 1.0)
    $sk = End-Sketch $d; $vane = Extrude-Mid $d $sk 6.45
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 17)
    # arms: x 46.5-50, r 45-51.6, 6 mm wide (4, 90 degrees)
    $p2 = Add-OffsetPlane $d $pl[2] 48.25
    Start-Sketch $d $p2
    # arm end R51.6 arc: centring fit in the cover sleeve (O103.2 H7/g6)
    $ap = @(, @(48.25, 45, -3)); foreach ($k in -6..6) { $t = $k * 3.3 / 6 * [Math]::PI / 180; $ap += , @(48.25, (51.6 * [Math]::Cos($t)), (51.6 * [Math]::Sin($t))) }
    $ap += , @(48.25, 45, 3)
    Add-Poly $d $ap
    $sk2 = End-Sketch $d; $arm = Extrude-Mid $d $sk2 3.5
    [void](Pattern-Circ $d $ax $arm 4)   # 4 arms: EO4 crosses the impeller modes at 129 % speed (6 arms: EO6 x mode 2 at exactly 100 %)
    [void](Radial-Holes $d $ax 48.25 50.1 2.5 4 3.0)         # M3 tap drill
    [void](Axial-Holes $d $ax 47.5 17 2.5 4 3.4)             # tunnel flange screws, M3 tap drill (screws from behind)
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

# Shaft tunnel: AISI 321 (hot rear end). Front flange (x 49-51) screwed to the diffuser, rear flange (x 179-181) to the NGV.
# Bearing seats O22.1 (0.05 mm radial clearance to the outer ring), 2 O-ring grooves per seat (Viton 22x1, groove O23.7),
# circlip grooves (O23.0), oil holes (210 degrees)
$Parts['Shaft_Tunnel'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(49,11.05), @(49,13.0), @(47,13.0), @(47,13.7), @(49,13.7), @(49,20), @(51,20), @(51,13.5), @(179,13.5), @(179,17.2), @(181,17.2), @(181,13.5),
                            @(183,13.5), @(183,11.05), @(182.2,11.05), @(182.2,11.85), @(180.8,11.85), @(180.8,11.05),
                            @(178.2,11.05), @(178.2,11.85), @(176.8,11.85), @(176.8,11.05), @(175,11.05), @(175,11.5),
                            @(174,11.5), @(174,11.05), @(173,11.05), @(173,11.5), @(58,11.5), @(58,11.05), @(57,11.05),
                            @(57,11.85), @(55.6,11.85), @(55.6,11.05), @(52.4,11.05), @(52.4,11.85), @(51,11.85),
                            @(51,11.05), @(50.5,11.05), @(50.5,11.5), @(49.5,11.5), @(49.5,11.05)) @(0,0,240,0))
    $ax = Add-XAxis $d
    [void](Axial-Holes $d $ax 50 17 3.2 4 2.4)               # front flange M3 clearance (screw head behind)
    [void](Axial-Holes $d $ax 180 15.4 2.1 4 2.4)            # rear flange M2.5 tap drill
    [void](Tube-Ang $d $ax 210 @(54, 10.8) @(54, 14) 0 0.4 $true)       # front bearing oil hole O0.8
    [void](Tube-Ang $d $ax 210 @(172.5, 11) @(172.5, 14) 0 0.4 $true)  # rear bearing oil hole O0.8
    Set-Mat $d $M321
    return $d
}

# Combustor liner: Hastelloy X 0.8 mm (CAD: AISI 304). Rear ends slip into the NGV sockets,
# front located axially by 3 radial pins (x 80). 6 vaporiser sticks, 3 rows of main holes, 5 rows of cooling holes
$Parts['Combustor'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(176.6,31.6), @(171,31.6), @(163,46), @(70,46), @(60,38), @(60,24), @(70,18), @(163,18),
                            @(173,19.9), @(177.2,19.9)) @(0,0,240,0) $true 0.8 $false)
    $ax = Add-XAxis $d
    $stick = Tube-X $d 57 95 31 1.5 2.0
    [void](Pattern-Circ $d $ax $stick 6)
    $holes = Get-Content (Join-Path $PSScriptRoot 'combustor_holes.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($h in $holes) {
        [void](Radial-Holes $d $ax $h.x 46 $h.outer_d $h.outer_n)
        [void](Radial-Holes $d $ax $h.x 18 $h.inner_d $h.inner_n)
    }
    foreach ($x in 115, 150, 160) { [void](Radial-Holes $d $ax $x 46 1.9 24) }   # wall cooling (outer)
    foreach ($x in 115, 150) { [void](Radial-Holes $d $ax $x 18 1.4 22) }       # wall cooling (inner): 22 holes (12 holes: EO12 x turbine mode 2 at idle)
    [void](Radial-Holes $d $ax 86 46 5.2 1)       # glow plug
    [void](Radial-Holes $d $ax 80 46 3.2 3)       # locating pins
    Set-Mat $d 'AISI 304'
    return $d
}

# NGV: Inconel 625/718 (CAD: AISI 304). 23 vanes; inner ring + tunnel web (4xM2.5),
# outer ring: front socket (combustor), casing joint (6xM2.5), turbine shroud ring (tip clearance 0.6 mm), nozzle joint
$Parts['NGV_Stator'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(174,18.4), @(186,18.4), @(186,19.5), @(174,19.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(181,13.6), @(182.5,13.6), @(182.5,18.4), @(181,18.4)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(173,32.0), @(173,34), @(186,34), @(186,35), @(198,35), @(198,32.5), @(186,32.5), @(186,31.0),
                            @(177,31.0), @(177,32.0)) @(0,0,240,0))
    # v5b: 2D RANS (cascade.py CASCADE_NGV) -> with a 5.2 mm chord the flow left at 52.5 degrees (target 64.3, mass flow +36 %).
    # Chord 8.0, twisted metal angles hub/mid/tip 70/71/73 -> flow 65.1/64.6/64.4 degrees (2D), but the 3D CFD (ngv3d.py)
    # showed a capacity deficit: the NGV annulus (r 19.5-31.0) is 10 % smaller than the meanline turbine annulus, so the
    # exit flow angle for the design swirl is ~61 deg. v5c: metal angles 66/67/69 -> throat 9.17 cm2 (+14 %)
    # v5d (final): 64/66/68 -> throat 9.48 cm2; 3D Euler with radial-equilibrium outlet: capacity -1.0 / +0.2 %
    $vane = Loft-Blade $d @(@(19.0, 0, 64.0), @(25.25, 0, 66.0), @(31.5, 0, 68.0)) 177.6 8.0 0.8
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 23)
    [void](Axial-Holes $d $ax 181.75 15.4 2.7 4 1.6)        # tunnel screws M2.5 clearance (head behind)
    [void](Radial-Holes $d $ax 183 33.0 2.1 6 2.0)          # outer casing screws M2.5 (blind)
    [void](Radial-Holes $d $ax 194 34.25 2.1 6 1.5)         # nozzle screws M2.5 (blind)
    Set-Mat $d 'AISI 304'
    return $d
}

# Outer casing: AISI 321 0.8 mm sheet (rolled + welded + spun cone)
$Parts['Outer_Casing'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(45.5,55), @(172,55), @(180,34.4), @(186,34.4)) @(0,0,240,0) $true 0.8 $false)
    $ax = Add-XAxis $d
    [void](Radial-Holes $d $ax 48.25 55 3.2 4 3)   # cover + diffuser screws
    [void](Radial-Holes $d $ax 51.8 55 3.4 1 3)    # fuel inlet
    [void](Radial-Holes $d $ax 80 55 3.2 3 3)      # combustor pins
    [void](Radial-Holes $d $ax 86 55 5.2 1 3)      # glow plug
    [void](Radial-Holes $d $ax 183 34.4 2.7 6 3)   # NGV screws
    [void](Tube-Ang $d $ax 210 @(54, 53) @(54, 57) 0 0.7 $true)       # oil inlet (front)
    [void](Tube-Ang $d $ax 210 @(57.6, 53) @(57.6, 57) 0 0.7 $true)   # oil inlet (rear)
    Set-Mat $d $M321
    return $d
}

$Parts['Nozzle'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(192,35.4), @(199,35.4), @(205.5,33.0), @(235,24.9)) @(0,0,250,0) $true 0.8 $false)
    $ax = Add-XAxis $d
    [void](Radial-Holes $d $ax 194 35.4 2.7 6 3)   # screws to the NGV shroud ring
    [void](Radial-Holes $d $ax 225 27.6 1.6 1 3)   # EGT thermocouple
    Set-Mat $d $M321
    return $d
}

$Parts['Tail_Cone'] = {   # 0.8 mm sheet cone (open front: the rear nut sits inside), 3 struts welded to the nozzle
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(199.5,19), @(235,10), @(239.5,1.2)) @(0,0,250,0) $true 0.8 $false)
    Start-Sketch $d $pl[0]
    Add-Poly $d @(@(203,17.9), @(209,16.4), @(209,31.42), @(203,33.3))
    $sk = End-Sketch $d; $strut = Extrude-Mid $d $sk 1.5
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $strut 3)
    Set-Mat $d $M321
    return $d
}

# Fuel manifold (O3, x 51.8, r 31) + 6 needles (O1.2) into the sticks + feed tube; oil lines O1.2 (210 degrees)
$Parts['Fuel_Oil_Lines'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d (Arc-Pts 51.8 31 1.5 0 345 23) @(0,0,240,0))
    $ax = Add-XAxis $d
    $needle = Tube-X $d 53.0 58.0 31 0.25 0.6
    [void](Pattern-Circ $d $ax $needle 6)
    [void](Tube-Y $d 32.0 54.2 51.8 0.75 1.5)
    [void](Tube-Ang $d $ax 210 @(54, 13.5) @(54, 54.2) 0.3 0.6)
    [void](Tube-Ang $d $ax 210 @(57.6, 14.75) @(57.6, 54.2) 0.3 0.6)
    [void](Tube-Ang $d $ax 210 @(57.6, 14.75) @(172.5, 14.75) 0.3 0.6)
    [void](Tube-Ang $d $ax 210 @(172.5, 13.5) @(172.5, 14.75) 0.3 0.6)
    Set-Mat $d 'AISI 304'
    return $d
}

$Parts['Glow_Plug'] = {   # envelope of a model-jet glow plug (O5), screwed into an M6 boss welded to the casing
    $d = New-PartDoc
    [void](Tube-Y $d 43.5 62 86 0 2.5)
    Set-Mat $d 'AISI 304'
    return $d
}

Log "==== Turbojet v5 (manufacturing model) started ===="
$Saved = Build-Parts $Parts $Only
if (-not $SkipAssembly) {
    $asm = Build-Assembly $Saved 'Turbojet_Assembly_v5'
    if ($asm) {
        Check-Assembly $asm ([ordered]@{
            'v5_1_outside.png'       = @()
            'v5_2_casing_hidden.png' = @('Outer_Casing', 'Compressor_Cover', 'Nozzle')
            'v5_3_rotor.png'         = @('Outer_Casing', 'Compressor_Cover', 'Nozzle', 'Combustor', 'Shaft_Tunnel', 'Diffuser',
                                         'NGV_Stator', 'Tail_Cone', 'Fuel_Oil_Lines', 'Glow_Plug')
        })
    }
}
Log "==== Done ===="
