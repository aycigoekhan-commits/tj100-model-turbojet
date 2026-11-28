# Power Jets WU (Whittle Unit), 1. model, 1937 - temsili yeniden yapim modeli
# Kullanim (SolidWorks acikken):
#   powershell -ExecutionPolicy Bypass -File build_wu.ps1 [-Only WU_Mil,WU_Turbin] [-SkipAssembly]
#
# OLCU TABLOSU (mm)                       DEGER        KAYNAK
#   Kompresor carki capi                  482.6        Kaynak: 19 in, cift tarafli, Hiduminium RR56
#   Cark kanat sayisi                     30 / taraf   Kaynak (ikincil): 30 kanat
#   Kompresor tarafindan genislik         ~1143        Kaynak: ~45 in  (salyangoz dis capi 1144 ile saglandi)
#   Turbin uc capi                        400          Kaynak (tasarim verisi): 15.75 in; spesifikasyon 14 in diyor
#   Turbin kanat sayisi                   66           Kaynak: 66 kanat, tek kademe eksenel, NGV yok
#   Turbin kanat profili                  HESAP        meanline.py: kamburlu impuls kanadi +54.8/-57 deg, cx 38
#   Uzunluk (jet borusu haric)            ~1707        Kaynak: ~67.2 in (turbin cikisi ~1420'de; jet borusu 1420-2000)
#   Goz (inducer) capi 260 / gobek 150    TAHMIN       11.7 kg/s, iki taraf, ~150 m/s eksenel hiz
#   Turbin kanat yuksekligi 68 (r 134-202) TAHMIN      sureklilik denklemi, Va ~250 m/s
#   Nozul cikis capi 265                  HESAP        wu_cycle.py: A5 ~ 532 cm2
#   Sarmal kanal D260, yanma odasi D420   TAHMIN       debi ve ~60 m/s hiza gore
#   Yerlesim (yanma odasi ustte, motor eksenine paralel, turbin girisinde salyangoz) TEMSILI
param([string[]]$Only = @(), [switch]$SkipAssembly)
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
$Only = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
Init-Log (Join-Path $PSScriptRoot 'cad_wu')
Close-All

$Parts = [ordered]@{}

# Ana mil: kompresor gobeginden turbin diskine (D80)
$Parts['WU_Mil'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(255,0), @(1405,0), @(1405,40), @(255,40)) @(0,0,2100,0))
    Set-Mat $d ('AISI 4340 ' + [char]0x00C7 + 'elik, normalize')
    return $d
}

# Cift tarafli radyal kompresor carki: D482.6, her yuzde 30 kanat
$Parts['WU_Kompresor_Carki'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(255,40), @(255,75), @(275,90), @(295,120), @(312,170), @(322,241), @(338,241),
                              @(348,170), @(365,120), @(385,90), @(405,75), @(405,40)) @(0,0,700,0))
    Start-Sketch $d $pl[0]
    # on yuz kanadi (meridyen profili)
    Add-Poly $d @(@(255,76), @(255,130), @(270,133), @(285,145), @(298,170), @(306,205), @(310,241.3),
                  @(324,241.3), @(315,170), @(298,120), @(278,90), @(258,75))
    # arka yuz kanadi (x' = 660 - x ayna)
    Add-Poly $d @(@(405,76), @(405,130), @(390,133), @(375,145), @(362,170), @(354,205), @(350,241.3),
                  @(336,241.3), @(345,170), @(362,120), @(382,90), @(402,75))
    $sk = End-Sketch $d; $vanes = Extrude-Mid $d $sk 5.0
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $vanes 30)
    Set-Mat $d '7075-T6 (SN)'   # gercekte Hiduminium RR56 (kutuphanede yok)
    return $d
}

# Burun / on yatak kapagi
$Parts['WU_Burun'] = {
    $d = New-PartDoc
    [void](Rev-Profile $d @(@(120,0), @(254,0), @(254,72), @(200,62), @(150,38)) @(0,0,300,0))
    Set-Mat $d '6061-T6 (SS)'
    return $d
}

# Kompresor gobegi: on/arka giris agizlari, kanatsiz difuzor duvarlari ve toroidal salyangoz (5 mm sac)
$Parts['WU_Kompresor_Govdesi'] = {
    $d = New-PartDoc
    $front = @(@(150,172), @(200,143), @(253,135), @(268,138), @(282,150), @(295,175), @(302,210), @(305,245), @(305,391.5))
    $volute = Arc-Pts 330 480 92 (-105.77) (-434.23) 40
    $volute = $volute[1..($volute.Count - 2)]
    $rear = @(@(355,391.5), @(355,245), @(358,210), @(365,175), @(378,150), @(392,138), @(407,135), @(460,143), @(510,172))
    [void](Rev-Profile $d ($front + $volute + $rear) @(0,0,700,0) $true 5.0 $false)
    Set-Mat $d 'AISI 304'
    return $d
}

# Yatak tuneli (kompresor ile turbin arasi mil muhafazasi)
$Parts['WU_Yatak_Tuneli'] = {
    $d = New-PartDoc
    [void](Tube-X $d 420 1305 0 55 65)
    Set-Mat $d 'AISI 304'
    return $d
}

# Tek buyuk sarmal kanal: salyangoz ustunden yukari, dirsek, yanma odasina
$Parts['WU_Sarmal_Kanal'] = {
    $d = New-PartDoc
    [void](Tube-Y $d 576 750 330 125 130)
    [void](Sphere-Hollow $d 330 750 130 125)
    [void](Tube-X $d 330 600 750 125 130)
    Set-Mat $d 'AISI 304'
    return $d
}

# Duz akisli tek yanma odasi (D420) + cikis dirsegi + turbin salyangozuna inen boru
$Parts['WU_Yanma_Odasi'] = {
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

# Turbin giris salyangozu (NGV yok - donme salyangozdan), on/arka duvarlar, turbin cemberi
$Parts['WU_Turbin_Salyangozu'] = {
    $d = New-PartDoc
    $outer = Arc-Pts 1335 320 100 0 360 40; $outer = $outer[0..($outer.Count - 2)]
    $inner = Arc-Pts 1335 320 95 0 360 40;  $inner = $inner[0..($inner.Count - 2)]
    $pl = Get-Planes $d
    Start-Sketch $d $pl[0]
    Add-Poly $d $outer; Add-Poly $d $inner
    Add-AxisLine $d 0 2100
    $sk = End-Sketch $d; [void](Revolve $d $sk)
    [void](Rev-Profile $d @(@(1312.5,135), @(1317.5,135), @(1317.5,228), @(1312.5,228)) @(0,0,2100,0))   # on duvar
    [void](Rev-Profile $d @(@(1352.5,203), @(1357.5,203), @(1357.5,228), @(1352.5,228)) @(0,0,2100,0))   # arka duvar
    [void](Tube-X $d 1355 1420 0 203 208)                                                                 # turbin cemberi
    Set-Mat $d 'AISI 304'
    return $d
}

# Tek kademe eksenel turbin: uc D400, 66 kanat
$Parts['WU_Turbin'] = {
    $d = New-PartDoc; $pl = Get-Planes $d
    [void](Rev-Profile $d @(@(1338,40), @(1338,90), @(1350,135), @(1390,135), @(1400,90), @(1400,40)) @(0,0,2100,0))
    # Kamburlu itki (impuls) kanadi - meanline.py: giris +54.8 deg, cikis -54.5 deg (+~2.5 sapma), cx 38 (Zweifel ~0.8)
    # burulmali (serbest girdap): giris 67.5 / 54.8 / 33.4, cikis -50.7 / -57 / -61.9 deg (gobek / orta / uc)
    $blade = Loft-Blade $d @(@(134, 67.5, -50.7), @(167.5, 54.8, -57), @(201.5, 33.4, -61.9)) 1352 38 4.0
    $ax = Add-XAxis $d
    [void](Pattern-Circ $d $ax $blade 66)
    Set-Mat $d 'AISI 304'   # gercekte Firth-Vickers Stayblade
    return $d
}

# Jet borusu + yakinsak nozul + kuyruk konisi ve 3 destek kolu
$Parts['WU_Egzoz'] = {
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

Log "==== Whittle WU modelleme basladi ===="
$Saved = Build-Parts $Parts $Only
if (-not $SkipAssembly) {
    $asm = Build-Assembly $Saved 'Whittle_WU_Montaj'
    if ($asm) {
        Check-Assembly $asm ([ordered]@{
            'wu_1_dis.png'        = @()
            'wu_2_ic.png'         = @('WU_Kompresor_Govdesi', 'WU_Turbin_Salyangozu', 'WU_Egzoz')
            'wu_3_rotor.png'      = @('WU_Kompresor_Govdesi', 'WU_Turbin_Salyangozu', 'WU_Egzoz', 'WU_Sarmal_Kanal', 'WU_Yanma_Odasi', 'WU_Yatak_Tuneli', 'WU_Burun')
        })
    }
}
Log "==== Bitti ===="
