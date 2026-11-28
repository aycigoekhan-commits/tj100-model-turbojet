# Basit turbojet (model jet, 100 N) - v2: meanline sonuclariyla duzeltilmis geometri
# Ilk surum: build_turbojet_v1.ps1 -> cad\ ; bu surum -> cad_v2\
# Kullanim (SolidWorks acikken):
#   powershell -ExecutionPolicy Bypass -File build_turbojet.ps1 [-Only Turbin,NGV_Stator] [-SkipAssembly]
#
# v1 -> v2 DEGISIKLIKLERI (meanline.py bulgulari)
#   Cark cikis genisligi b2      2.0 mm  -> 5.5 mm  (2 mm'de cark cikisi bogululuyordu)
#   Cark kanatlari               12      -> 12 ana + 12 ara kanat (kayma faktoru 0.835 -> 0.918)
#   Govde (cark ortusu)          kanat ucunu her yerde 0.4 mm aciklikla izler (v5, RANS sonrasi)
#   Difuzor                      on duvar x=35.1, arka duvar x=41.5 (genislik 6.4 mm, v5)
#   NGV                          duz levha -> kamburlu, giris 0 deg, cikis 66 deg (akis 64.1 + 2 sapma)
#   Turbin kanatlari             27 duz levha, cx 5 mm -> 40 kamburlu kanat, cx 7.6 mm
#                                giris +37.3 deg, cikis -55 deg (akis -52.3 + ~3 sapma), Zweifel ~0.81
#   Turbin diski                 kanat kokunu tasiyacak sekilde x 186.5-196 boyunca r=20 jant
#   Burulma                      NGV ve turbin kanatlari gobek/orta/uc kesitlerinden loft (serbest girdap acilari)
param([string[]]$Only = @(), [switch]$SkipAssembly)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
Init-Log (Join-Path $PSScriptRoot 'cad_v2')
Close-All

$Parts = [ordered]@{}

$Parts['Mil'] = {
    $d = New-PartDoc
    # v4: kademeli boru mil (rotordinamik.py): O8 muylular (608 rulman), rulmanlar arasi O20/O14 boru x 56-172
    # -> bukulme kritigi > %160; O-halkali yataklarla rijit govde kritikleri %14-21 (rolanti altinda)
    [void](Rev-Profile $d @(@(10,0), @(56,0), @(56,7), @(172,7), @(172,0), @(197,0), @(197,4), @(175,4), @(175,6),
                            @(172,10), @(56,10), @(53,6), @(53,4), @(10,4)) @(0,0,240,0))
    Set-Mat $d ('AISI 4340 ' + [char]0x00C7 + 'elik, normalize')
    return $d
}

# Rulmanlar: 2 x 608 hibrit seramik (O8 x O22 x 7), on x 45.5-52.5, arka x 176-183 (zarf modeli)
$Parts['Rulmanlar'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(45.5,4), @(52.5,4), @(52.5,11), @(45.5,11)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(176,4), @(183,4), @(183,11), @(176,11)) @(0,0,240,0))
    Set-Mat $d ('AISI 4340 ' + [char]0x00C7 + 'elik, normalize')   # gercekte 52100 halkalar + Si3N4 bilyalar
    return $d
}

# Kanat ucu (ortu tarafi) meridyen cizgisi: giris r=23.4, cikis x 35.5-41 @ r=33 (b2 = 5.5 mm)
$script:Tip = @(@(18,23.4), @(24,23.6), @(28,24.5), @(31,26.2), @(33.3,28.8), @(34.8,31.5), @(35.5,33))
$script:Root = @(@(41,33), @(39,24.5), @(36,17.5), @(32,12.5), @(26,9))   # gobek icine 0.5 mm gomulu

$Parts['Kompresor_Carki'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(18,4), @(18,8), @(26,9.5), @(32,13), @(36,18), @(39,25), @(41,33), @(45,33), @(45,4)) @(0,0,60,0))
    # ana kanat (12): x >= 27.5 duz radyal bolum
    Start-Sketch $d $pl[0]
    Add-Poly $d (@(@(27.5,9.875), @(27.5,24.27)) + ($script:Tip | Where-Object { $_[0] -ge 28 }) + $script:Root[0..3])
    $sk = End-Sketch $d; $blade = Extrude-Mid $d $sk 1.2
    # inducer (x 18-28): radyal elemanli kamburlu bolum, theta(x) = 0.242*(1-(x-18)/10)^3 rad
    # giris kanat acisi tan(beta) = r*|dtheta/dx| -> uc (r 23.4) 59.5 deg, gobek (r 7.5) 28.6 deg = meanline akis acilari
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
    # ara kanat (12): x=30'dan baslar, ana kanatlarin tam ortasinda (15 deg)
    $spl = @(@(30,11.4), @(30,25.6)) + ($script:Tip | Where-Object { $_[0] -gt 30 }) + $script:Root[0..3]
    $plane = Add-AnglePlane $d $pl[0] $ax 15
    Start-Sketch $d $plane
    $c = [Math]::Cos(15 * [Math]::PI / 180); $s = [Math]::Sin(15 * [Math]::PI / 180)
    $sign = 1; if ([Math]::Abs((Sk-Z 30 (25 * $c) (25 * $s))) -gt 0.01) { $sign = -1 }
    if ([Math]::Abs((Sk-Z 30 (25 * $c) (-25 * $s))) -gt 0.01 -and $sign -lt 0) { throw 'Ara kanat duzlemi yonu bulunamadi' }
    Add-Poly $d @($spl | ForEach-Object { , @($_[0], ($_[1] * $c), ($sign * $_[1] * $s)) })
    $sk2 = End-Sketch $d; $split = Extrude-Mid $d $sk2 1.0
    [void](Pattern-Circ $d $ax $split 12)
    Set-Mat $d '7075-T6 (SN)'
    return $d
}

# Govde: ince cidar (2 mm, orta duzlem). Cark ortusu yeniden cizildi; on difuzor duvari x=33.8 (ic yuzey 34.8)
$Parts['Govde'] = {
    $d = New-PartDoc
    # v5: orta cizgi = kanat ucu (Tip) 1.4 mm disari ofset -> ic yuzey ile kanat ucu arasi her yerde 0.4 mm
    #     (RANS: eski 0.5-1.1 mm bosluk ile eta_c ~0.69; on difuzor duvari ic yuzeyi x=35.1)
    [void](Rev-Profile $d @(@(0,30), @(8,26.5), @(17.95,24.8), @(23.82,24.99), @(27.49,25.82), @(30.11,27.3),
                            @(32.15,29.61), @(33.55,32.14), @(34.1,33.31), @(34.1,48), @(46,55), @(175,55), @(184,33.5), @(205,33.5),
                            @(235,25.5)) @(0,0,240,0) $true 2.0 $false)
    Set-Mat $d 'AISI 304'
    return $d
}

# Mil tuneli + arka difuzor duvari (on yuzu x=41.5)
$Parts['Mil_Tuneli'] = {
    $d = New-PartDoc
    # v4: rulman yuvali tunel - on yuva x 45.5-53 (O22), arka yuva x 176-183 (O22), arasi O23 delik (boru mil O20)
    # (uretimde yuvalara O-halka kanallari: yatak radyal rijitligi ~1e6 N/m, sonum)
    [void](Rev-Profile $d @(@(41.5,35), @(41.5,46), @(49,46), @(49,15), @(55,13.5), @(183,13.5), @(183,11), @(176,11),
                            @(176,11.5), @(53,11.5), @(53,11), @(45.5,11), @(45.5,13), @(47,13), @(47,44), @(43.5,44),
                            @(43.5,35)) @(0,0,240,0))
    # v3: kanatli difuzor - 17 kanat, r 35.5 -> 45, akis acisi (radyalden) 72.7 -> 55 deg (meanline.py)
    # kanat plakadan (x=41.5) one dogru 34.85'e uzanir (govde ic yuzeyi x=34.8, 0.05 mm bosluk)
    $pl = Get-Planes $d
    # v5: govde on duvari x=35.1'e geldi -> kanat 35.15 .. 41.55 (genislik 6.4, orta 38.35)
    $plane = Add-OffsetPlane $d $pl[2] 38.35
    Start-Sketch $d $plane
    if ([Math]::Abs((Sk-Z 38.35 40 0)) -gt 0.01) { throw 'Difuzor duzlemi yanlis konumda' }
    Add-Poly $d (DiffVane-Pts 38.35 35.5 45.0 72.7 55.0 1.0)
    $sk = End-Sketch $d; $vane = Extrude-Mid $d $sk 6.4
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 17)
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

$Parts['Yanma_Odasi'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(179.3,31.6), @(166,46), @(70,46), @(60,38), @(60,24), @(70,16), @(166,16), @(179.3,18.9)) `
        @(0,0,240,0) $true 1.2 $false)
    # v3: yanma.py on tasarimi - buharlastirici cubuklar ve gomlek delikleri (yanma_delikler.json)
    $ax = Add-XAxis $d
    # 6 buharlastirici cubuk (ic O3, dis O4); 6-katli duzen turbin kanat modlarindan >= %20 uzak (campbell.py)
    $stick = Tube-X $d 57 95 31 1.5 2.0
    [void](Pattern-Circ $d $ax $stick 6)
    $holes = Get-Content (Join-Path $PSScriptRoot 'yanma_delikler.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($h in $holes) {
        [void](Radial-Holes $d $ax $h.x 46 $h.dis_d $h.dis_n)
        [void](Radial-Holes $d $ax $h.x 16 $h.ic_d $h.ic_n)
    }
    Set-Mat $d 'AISI 304'   # gercekte Hastelloy X / Inconel 600 gomlek saci onerilir (kutuphanede yok)
    return $d
}

# NGV: 21 kamburlu kanat, giris 0 deg -> cikis 66 deg
$Parts['NGV_Stator'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(180,18.4), @(186,18.4), @(186,19.5), @(180,19.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(180,31.0), @(186,31.0), @(186,32.2), @(180,32.2)) @(0,0,240,0))
    # v4: sabit girdap (sabit lule acisi) - cikis acisi tum aciklikta 66.3 deg (akis 64.3 + 2 sapma)
    # (v2-v3 serbest girdap 71.9/66.1/60.8 idi; gobekte reaksiyon -0.35 ve Y=0.73 kayip -> cascade.py)
    $vane = Loft-Blade $d @(@(19.0, 0, 66.3), @(25.25, 0, 66.3), @(31.5, 0, 66.3)) 180.4 5.2 0.8
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 23)
    Set-Mat $d 'AISI 304'
    return $d
}

# Turbin: disk + 40 kamburlu kanat (r 19.3-31.9), giris +37.3 deg, cikis -55 deg
$Parts['Turbin'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    # disk: kalinlastirilmis gobek (hub boss) x 183.5-197.5, r <= 10 (termal+merkezkac FEA: delik 590 MPa idi)
    [void](Rev-Profile $d @(@(183.5,4), @(183.5,10), @(186.5,13), @(186.5,18), @(187,20), @(195.5,20), @(196,18),
                            @(196,13), @(197.5,10), @(197.5,4)) @(0,0,240,0))
    # burulmali (serbest girdap): giris 60.3 / 37.3 / 2.2, cikis -49.7 / -57.7 / -63.6 deg (gobek / orta / uc)
    # cikis acilari: akis acisi + 5.4 deg sapma (SU2 kafes CFD'si, cascade.py; ilk tahmin 3 deg idi)
    # SON (sabit girdap, 103 470 rpm): giris 46.1 / 37.3 / 21.0, cikis -51.7 / -57.7 / -64.9 deg
    # gobek = v4 kesiti (Y 0.153; v5'te -47.7 ile Y 0.252 ve Mach 1.30 cikti), uc = v5 kesiti (aci hedefte, Y 0.074)
    # Uretim modeli: spline kesitli kanat (puruzsuz loft yuzeyleri) + kok radyusu R0.5
    # (poligon kesitte fillet olusmuyordu: 26 kucuk yuz birlesimi)
    $blade = Loft-Blade $d @(@(19.0, 46.1, -51.7), @(25.6, 37.3, -57.7), @(31.9, 21.0, -64.9)) 187.4 7.6 1.0 $true
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 40)
    foreach ($rf in 0.5, 0.4, 0.3) {
        try { [void](Root-Fillet-Body $d 20.0 $rf); break } catch { Log "  kok fillet R$rf olmadi: $($_.Exception.Message)" }
    }
    Set-Mat $d 'AISI 304'   # uretim malzemesi: Inconel 713C (dokum blisk) - kutuphanede yok
    return $d
}

$Parts['Kuyruk_Konisi'] = {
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

Log "==== Turbojet v2 modelleme basladi ===="
$Saved = Build-Parts $Parts $Only
if (-not $SkipAssembly) {
    $asm = Build-Assembly $Saved 'Turbojet_Montaj_v2'
    if ($asm) {
        Check-Assembly $asm ([ordered]@{
            'v2_1_dis.png'      = @()
            'v2_2_govdesiz.png' = @('Govde')
            'v2_3_rotor.png'    = @('Govde', 'Yanma_Odasi', 'Mil_Tuneli', 'Kuyruk_Konisi')
        })
    }
}
Log "==== Bitti ===="
