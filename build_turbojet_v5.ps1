# Model jet v5 - IMALAT MODELI (prototip_degerlendirme.html engelleyici maddeleri E1-E8 ve O1-O6)
#   E1 Govde -> Kompresor_Kapagi (talasli Al) + Dis_Govde (0.8 mm 321 sac) + Nozul
#   E2 Yuk yolu: difuzor kollari radyal vidayla kapak+govdeye, tunel flansi difuzore (4xM3), NGV tunele (4xM2.5),
#      govde NGV'ye (6xM2.5), nozul NGV ortu halkasina (6xM2.5), yanma odasi NGV'ye kayar gecme + 3 radyal pim
#   E3 Rotor yigini: burun somunu (M8x0.75) -> cark -> ayar pulu -> on rulman -> mil omzu;
#      arka somun -> turbin -> ara burc -> arka rulman -> mil omzu (surtunmeyle tork aktarimi)
#   E4 Cark arka gobegi (hub boss) x 45 -> 50; on rulman 5 mm geri (x 50.5-57.5)
#   E5 Rulman yuvalari: O22.1, iki O-halka kanali, segman kanallari, arka dalga yay (on yuk)
#   E6 Yakit halkasi + 6 igne, yag hatlari (on/arka rulman), kizdirma bujisi, EGT deligi, montaj flansi
#   E8 Ayar pulu (on): cark uc boslugu 0.40 mm montajda bu pulla ayarlanir
#   O1 NGV + turbin ortu halkasi (Inconel), O2 tunel paslanmaz celik, O5 gomlek sogutma delikleri
param([string[]]$Only = @(), [switch]$SkipAssembly)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
Init-Log (Join-Path $PSScriptRoot 'cad_v5')
Close-All

$Celik = 'AISI 4340 ' + [char]0x00C7 + 'elik, normalize'
$M321 = 'AISI 321 Tavl' + [char]0x0131 + ' Paslanmaz ' + [char]0x00C7 + 'elik (SS)'
$Parts = [ordered]@{}

# ------------------------------------------------------------------ ROTOR
# Mil: 4340, kaynakli uc parca (O20/O14 boru + iki uc tapasi, EB kaynak x~60 ve x~173), islah + muylu taslama
#   on dis M8x0.75 x 4-15, arka dis M8x0.75 x 199-206; omuzlar x = 57.5 (on rulman) ve 176 (arka rulman)
$Parts['Mil'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(4,0), @(60.5,0), @(60.5,7), @(172,7), @(172,0), @(206,0), @(206,4), @(176,4), @(176,6.5),
                            @(175,6.5), @(172,10), @(60.5,10), @(57.5,6.5), @(57.5,4), @(4,4)) @(0,0,240,0))
    Set-Mat $d $Celik
    return $d
}

$Parts['Burun_Somunu'] = {   # M8x0.75 kor somun + spinner; on ucu mars konisi icin
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(2,0), @(12,7.8), @(18,7.8), @(18,4), @(3.5,4), @(3.5,0)) @(0,0,30,0))
    Set-Mat $d $Celik
    return $d
}

$Parts['Arka_Somun'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(197.5,4), @(203.5,4), @(203.5,6.5), @(197.5,6.5)) @(190,0,210,0))
    Set-Mat $d $Celik
    return $d
}

$Parts['Ayar_Pulu_On'] = {   # nominal 0.50 mm; 0.30-0.70 mm takim, uc boslugu 0.40 +/- 0.03 mm'ye gore secilir
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(50,4), @(50.5,4), @(50.5,6.5), @(50,6.5)) @(40,0,60,0))
    Set-Mat $d $Celik
    return $d
}

$Parts['Ara_Burc_Arka'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(183,4), @(183.5,4), @(183.5,6.5), @(183,6.5)) @(175,0,190,0))
    Set-Mat $d $Celik
    return $d
}

# 2 x 608 hibrit seramik acisal temasli (O8 x O22 x 7), sirt sirta; on x 50.5-57.5, arka x 176-183
$Parts['Rulmanlar'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(50.5,4), @(57.5,4), @(57.5,11), @(50.5,11)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(176,4), @(183,4), @(183,11), @(176,11)) @(0,0,240,0))
    Set-Mat $d $Celik
    return $d
}

# DIN 472 - 22 ic segmanlar (on: rulman onunde, eksenel itkiyi tasir; arka: yay dayanagi) + dalga yay (20 N on yuk)
$Parts['Segman_Yay'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(49.5,9.5), @(50.5,9.5), @(50.5,11.5), @(49.5,11.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(174,9.5), @(175,9.5), @(175,11.5), @(174,11.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(175,8.5), @(176,8.5), @(176,11.0), @(175,11.0)) @(0,0,240,0))
    Set-Mat $d $Celik
    return $d
}

$script:Tip = @(@(18,23.4), @(24,23.6), @(28,24.5), @(31,26.2), @(33.3,28.8), @(34.8,31.5), @(35.5,33))
$script:Root = @(@(41,33), @(39,24.5), @(36,17.5), @(32,12.5), @(26,9))

# Cark: v5 - arka gobek (hub boss) x 45 -> 50 (mil deligi gerilmesi), on yuzu burun somununa dayanir
$Parts['Kompresor_Carki'] = {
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

$Parts['Turbin'] = {   # degismedi (v4 son geometri); uretim: Inconel 713C dokum + HIP (ya da 718 5 eksen)
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(183.5,4), @(183.5,10), @(186.5,13), @(186.5,18), @(187,20), @(195.5,20), @(196,18),
                            @(196,13), @(197.5,10), @(197.5,4)) @(0,0,240,0))
    $blade = Loft-Blade $d @(@(19.0, 46.1, -51.7), @(25.6, 37.3, -57.7), @(31.9, 21.0, -64.9)) 187.4 7.6 1.0 $true
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 40)
    foreach ($rf in 0.5, 0.4, 0.3) {
        try { [void](Root-Fillet-Body $d 20.0 $rf); break } catch { Log "  kok fillet R$rf olmadi: $($_.Exception.Message)" }
    }
    Set-Mat $d 'AISI 304'
    return $d
}

# ------------------------------------------------------------------ STATOR
# Kompresor kapagi: 6061-T6 talasli. Giris + montaj flansi (4xM3, r 36), ortu konturu (kanat ucuna 0.40 mm),
# difuzor on duvari (ic yuzey x 35.1), donus kanali ve arka manson (x 32.1-50, dis O109.2 = dis govde ic capi)
$Parts['Kompresor_Kapagi'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(-0.4,29.08), @(7.71,25.53), @(17.88,23.80), @(23.95,23.99), @(27.85,24.88), @(30.75,26.51),
                            @(32.97,29.03), @(34.44,31.68), @(35.10,33.09), @(35.10,47.5), @(40,51.6), @(50,51.6),
                            @(50,54.6), @(32.10,54.6), @(32.10,33.76), @(31.77,33.05), @(30.51,30.77), @(28.83,28.88),
                            @(26.76,27.71), @(23.56,26.98), @(18.09,26.81), @(8.58,28.43), @(6,29.56), @(6,40),
                            @(-0.4,40)) @(-10,0,60,0))
    $ax = Add-XAxis $d
    [void](Axial-Holes $d $ax 2.8 36 2.5 4 6.4)              # montaj flansi M3 dis dibi
    [void](Radial-Holes $d $ax 48.25 53.1 3.2 4 3.2)         # govde/difuzor vidalari (M3) manson gecisi
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

# Difuzor: 6061-T6. Arka duvar plakasi + 17 kanat (r 35.5-45, 72.7 -> 55 derece, genislik 6.4) + 4 baglanti kolu
$Parts['Difuzor'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(41.5,35), @(41.5,45.5), @(49,45.5), @(49,13.7), @(46,13.7), @(46,43.5), @(43.5,43.5),
                            @(43.5,35)) @(0,0,240,0))
    # kanatlar x 35.10-41.55: on uclari kapak on duvarina dayanir (kapagin eksenel referansi, E8)
    $plane = Add-OffsetPlane $d $pl[2] 38.325
    Start-Sketch $d $plane
    if ([Math]::Abs((Sk-Z 38.325 40 0)) -gt 0.01) { throw 'Difuzor duzlemi yanlis konumda' }
    Add-Poly $d (DiffVane-Pts 38.325 35.5 45.0 72.7 55.0 1.0)
    $sk = End-Sketch $d; $vane = Extrude-Mid $d $sk 6.45
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 17)
    # baglanti kollari: x 46.5-50, r 45-51.5, 6 mm genis (4 adet, 90 derece)
    $p2 = Add-OffsetPlane $d $pl[2] 48.25
    Start-Sketch $d $p2
    # kol ucu R51.6 yay: kapak mansonuna merkezleme gecmesi (O103.2 H7/g6)
    $ap = @(, @(48.25, 45, -3)); foreach ($k in -6..6) { $t = $k * 3.3 / 6 * [Math]::PI / 180; $ap += , @(48.25, (51.6 * [Math]::Cos($t)), (51.6 * [Math]::Sin($t))) }
    $ap += , @(48.25, 45, 3)
    Add-Poly $d $ap
    $sk2 = End-Sketch $d; $arm = Extrude-Mid $d $sk2 3.5
    [void](Pattern-Circ $d $ax $arm 4)   # 4 kol: EO4 cark modlarini %129 devirde keser (6 kolda EO6 x mod 2 tam %100 idi)
    [void](Radial-Holes $d $ax 48.25 50.1 2.5 4 3.0)         # M3 dis dibi
    [void](Axial-Holes $d $ax 47.5 17 2.5 4 3.4)             # tunel flansi vidalari M3 dis dibi (vidalar arkadan)
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

# Mil tuneli: AISI 321 (arka ucu sicak). On flans (x 49-51) difuzore, arka flans (x 179-181) NGV'ye vidali.
# Rulman yuvalari O22.1 (dis bilezikle 0.05 mm radyal bosluk), her yuvada 2 O-halka kanali (Viton 20x1, kanal O23.7),
# segman kanallari (O23.0), yag delikleri (210 derece)
$Parts['Mil_Tuneli'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(49,11.05), @(49,13.0), @(47,13.0), @(47,13.7), @(49,13.7), @(49,20), @(51,20), @(51,13.5), @(179,13.5), @(179,17.2), @(181,17.2), @(181,13.5),
                            @(183,13.5), @(183,11.05), @(182.2,11.05), @(182.2,11.85), @(180.8,11.85), @(180.8,11.05),
                            @(178.2,11.05), @(178.2,11.85), @(176.8,11.85), @(176.8,11.05), @(175,11.05), @(175,11.5),
                            @(174,11.5), @(174,11.05), @(173,11.05), @(173,11.5), @(58,11.5), @(58,11.05), @(57,11.05),
                            @(57,11.85), @(55.6,11.85), @(55.6,11.05), @(52.4,11.05), @(52.4,11.85), @(51,11.85),
                            @(51,11.05), @(50.5,11.05), @(50.5,11.5), @(49.5,11.5), @(49.5,11.05)) @(0,0,240,0))
    $ax = Add-XAxis $d
    [void](Axial-Holes $d $ax 50 17 3.2 4 2.4)               # on flans M3 gecis (vida basi arkada)
    [void](Axial-Holes $d $ax 180 15.4 2.1 4 2.4)            # arka flans M2.5 dis dibi
    [void](Tube-Ang $d $ax 210 @(54, 10.8) @(54, 14) 0 0.4 $true)       # on rulman yag deligi O0.8
    [void](Tube-Ang $d $ax 210 @(172.5, 11) @(172.5, 14) 0 0.4 $true)  # arka rulman yag deligi O0.8
    Set-Mat $d $M321
    return $d
}

# Yanma odasi gomlegi: Hastelloy X 0.8 mm (CAD: AISI 304). Arka uclar NGV soketlerine kayar gecme,
# on taraf 3 radyal pimle (x 80) eksenel konumlanir. 6 buharlastirici cubuk, 3 sira ana delik, 5 sira sogutma deligi
$Parts['Yanma_Odasi'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(176.6,31.6), @(171,31.6), @(163,46), @(70,46), @(60,38), @(60,24), @(70,18), @(163,18),
                            @(173,19.9), @(177.2,19.9)) @(0,0,240,0) $true 0.8 $false)
    $ax = Add-XAxis $d
    $stick = Tube-X $d 57 95 31 1.5 2.0
    [void](Pattern-Circ $d $ax $stick 6)
    $holes = Get-Content (Join-Path $PSScriptRoot 'yanma_delikler.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($h in $holes) {
        [void](Radial-Holes $d $ax $h.x 46 $h.dis_d $h.dis_n)
        [void](Radial-Holes $d $ax $h.x 18 $h.ic_d $h.ic_n)
    }
    foreach ($x in 115, 150, 160) { [void](Radial-Holes $d $ax $x 46 1.9 24) }   # duvar sogutma (dis)
    foreach ($x in 115, 150) { [void](Radial-Holes $d $ax $x 18 1.4 22) }       # duvar sogutma (ic): 22 delik (12 delikte EO12 turbin mod 2 rolantide)
    [void](Radial-Holes $d $ax 86 46 5.2 1)       # kizdirma bujisi
    [void](Radial-Holes $d $ax 80 46 3.2 3)       # konum pimleri
    Set-Mat $d 'AISI 304'
    return $d
}

# NGV: Inconel 625/718 (CAD: AISI 304). 23 kanat; ic halka + tunel baglanti agi (4xM2.5 dis),
# dis halka: on soket (yanma odasi), govde baglantisi (6xM2.5), turbin ortu halkasi (uc boslugu 0.6 mm), nozul baglantisi
$Parts['NGV_Stator'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(174,18.4), @(186,18.4), @(186,19.5), @(174,19.5)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(181,13.6), @(182.5,13.6), @(182.5,18.4), @(181,18.4)) @(0,0,240,0))
    [void](Rev-Profile $d @(@(173,32.0), @(173,34), @(186,34), @(186,35), @(198,35), @(198,32.5), @(186,32.5), @(186,31.0),
                            @(177,31.0), @(177,32.0)) @(0,0,240,0))
    # v5b: 2B RANS (cascade.py KAFES_NGV) -> 5.2 mm kordda akis 52.5 derece (hedef 64.3, debi +%36). Kord 8.0, burulmali
    # metal acilari gobek/orta/uc 70/71/73 -> akis 65.1/64.6/64.4 derece, toplam kapasite -%1.4, Y 0.05-0.08
    $vane = Loft-Blade $d @(@(19.0, 0, 70.0), @(25.25, 0, 71.0), @(31.5, 0, 73.0)) 177.6 8.0 0.8
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vane 23)
    [void](Axial-Holes $d $ax 181.75 15.4 2.7 4 1.6)        # tunel vidalari M2.5 gecis (bas arkada)
    [void](Radial-Holes $d $ax 183 33.0 2.1 6 2.0)          # dis govde vidalari M2.5 (kor)
    [void](Radial-Holes $d $ax 194 34.25 2.1 6 1.5)         # nozul vidalari M2.5 (kor)
    Set-Mat $d 'AISI 304'
    return $d
}

# Dis govde: AISI 321 0.8 mm sac (kivirma + kaynak + sivama koni)
$Parts['Dis_Govde'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(45.5,55), @(172,55), @(180,34.4), @(186,34.4)) @(0,0,240,0) $true 0.8 $false)
    $ax = Add-XAxis $d
    [void](Radial-Holes $d $ax 48.25 55 3.2 4 3)   # kapak + difuzor vidalari
    [void](Radial-Holes $d $ax 51.8 55 3.4 1 3)    # yakit girisi
    [void](Radial-Holes $d $ax 80 55 3.2 3 3)      # yanma odasi pimleri
    [void](Radial-Holes $d $ax 86 55 5.2 1 3)      # kizdirma bujisi
    [void](Radial-Holes $d $ax 183 34.4 2.7 6 3)   # NGV vidalari
    [void](Tube-Ang $d $ax 210 @(54, 53) @(54, 57) 0 0.7 $true)       # yag girisi (on)
    [void](Tube-Ang $d $ax 210 @(57.6, 53) @(57.6, 57) 0 0.7 $true)   # yag girisi (arka)
    Set-Mat $d $M321
    return $d
}

$Parts['Nozul'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(192,35.4), @(199,35.4), @(205.5,33.0), @(235,24.9)) @(0,0,250,0) $true 0.8 $false)
    $ax = Add-XAxis $d
    [void](Radial-Holes $d $ax 194 35.4 2.7 6 3)   # NGV ortu halkasina vidalar
    [void](Radial-Holes $d $ax 225 27.6 1.6 1 3)   # EGT termokuplu
    Set-Mat $d $M321
    return $d
}

$Parts['Kuyruk_Konisi'] = {   # 0.8 mm sac koni (onu acik: arka somun icinde), 3 kol nozula kaynakli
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

# Yakit halkasi (O3, x 51.8, r 31) + 6 igne (O1.2) cubuklara + giris borusu; yag hatlari O1.2 (210 derece)
$Parts['Yakit_Yag_Hatlari'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d (Arc-Pts 51.8 31 1.5 0 345 23) @(0,0,240,0))
    $ax = Add-XAxis $d
    $ig = Tube-X $d 53.0 58.0 31 0.25 0.6
    [void](Pattern-Circ $d $ax $ig 6)
    [void](Tube-Y $d 32.0 54.2 51.8 0.75 1.5)
    [void](Tube-Ang $d $ax 210 @(54, 13.5) @(54, 54.2) 0.3 0.6)
    [void](Tube-Ang $d $ax 210 @(57.6, 14.75) @(57.6, 54.2) 0.3 0.6)
    [void](Tube-Ang $d $ax 210 @(57.6, 14.75) @(172.5, 14.75) 0.3 0.6)
    [void](Tube-Ang $d $ax 210 @(172.5, 13.5) @(172.5, 14.75) 0.3 0.6)
    Set-Mat $d 'AISI 304'
    return $d
}

$Parts['Kizdirma_Bujisi'] = {   # model jet kizdirma bujisi zarfi (O5), govdeye kaynakli M6 yuvaya vidali
    $d = New-PartDoc
    [void](Tube-Y $d 43.5 62 86 0 2.5)
    Set-Mat $d 'AISI 304'
    return $d
}

Log "==== Turbojet v5 (imalat modeli) basladi ===="
$Saved = Build-Parts $Parts $Only
if (-not $SkipAssembly) {
    $asm = Build-Assembly $Saved 'Turbojet_Montaj_v5'
    if ($asm) {
        Check-Assembly $asm ([ordered]@{
            'v5_1_dis.png'    = @()
            'v5_2_kesitsiz.png' = @('Dis_Govde', 'Kompresor_Kapagi', 'Nozul')
            'v5_3_rotor.png'  = @('Dis_Govde', 'Kompresor_Kapagi', 'Nozul', 'Yanma_Odasi', 'Mil_Tuneli', 'Difuzor', 'NGV_Stator',
                                  'Kuyruk_Konisi', 'Yakit_Yag_Hatlari', 'Kizdirma_Bujisi')
        })
    }
}
Log "==== Bitti ===="
