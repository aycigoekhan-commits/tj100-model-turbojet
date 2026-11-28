# Teknik resimler: her parca ve montaj icin A3 sayfa, 3. aci izdusumu (on/ust/sag) + bilgi notu -> PDF
# Kullanim: drawings.ps1  (SolidWorks acik)  -> cad_v2\resim\*.SLDDRW, *.pdf
. (Join-Path $PSScriptRoot 'sw_lib.ps1')
Init-Log (Join-Path $PSScriptRoot 'cad_v2')
$src = Join-Path $PSScriptRoot 'cad_v2'
$dst = Join-Path $src 'resim'
New-Item -ItemType Directory -Force $dst | Out-Null
$DrwTpl = (Get-ChildItem $tplDir -Filter *.DRWDOT | Select-Object -First 1).FullName

$BILGI = [ordered]@{
    'Mil'             = 'Ana mil  O8 x 187 mm  |  AISI 4340 islah celigi  |  yataklar: 2 x 608 rulman (on/arka)'
    'Kompresor_Carki' = 'Radyal kompresor carki  O66  |  12 ana + 12 ara kanat, b2 5.5 mm  |  7075-T6 (5 eksen CNC)  |  103 470 rpm'
    'Govde'           = 'Dis govde ve cark ortusu  |  2 mm AISI 304 sac (sivama/kaynak)  |  kanat ucu boslugu 0.4 mm (sabit)'
    'Mil_Tuneli'      = 'Mil tuneli + 17 kanatli difuzor  |  6061-T6  |  difuzor kanat acisi 72.7 -> 55 derece, genislik 6.4 mm'
    'Yanma_Odasi'     = 'Halkasal yanma odasi gomlegi  |  1.2 mm Hastelloy X (CAD: AISI 304)  |  6 buharlastirici, 6+6 delik x 3 sira'
    'NGV_Stator'      = 'Turbin lule halkasi (NGV)  |  23 kanat, cikis 66.3 derece  |  Inconel 713C hassas dokum'
    'Turbin'          = 'Turbin blisk  |  40 kanat (spline), kok radyusu R0.5, kalin gobek 14 mm  |  Inconel 713C hassas dokum + HIP  |  balans G2.5'
    'Kuyruk_Konisi'   = 'Kuyruk konisi + 3 destek kolu  |  AISI 321 / 304'
    'Turbojet_Montaj_v2' = 'MODEL JET v3 MONTAJ  |  itki 103 N @ 103 470 rpm  |  0.2525 kg/s  |  PR 2.54  |  TIT 1000 K  |  2.50 kg'
}

function Olcek([double]$maxmm) {
    foreach ($s in 2.0, 1.5, 1.0, 0.75, 0.5, 0.4) { if ($maxmm * $s -le 150) { return $s } }
    return 0.3
}

$liste = @(Get-ChildItem $src -Filter *.SLDPRT) + @(Get-Item (Join-Path $src 'Turbojet_Montaj_v2.SLDASM'))
foreach ($f in $liste) {
    $ad = $f.BaseName
    try {
        $type = if ($f.Extension -eq '.SLDASM') { 2 } else { 1 }
        $m = $null
        for ($t = 0; $t -lt 3 -and -not $m; $t++) { $m = I $sw 'OpenDoc' $f.FullName $type; if (-not $m) { Start-Sleep 3 } }
        if (-not $m) { throw 'model acilamadi' }
        $box = $null
        if ($type -eq 1) { try { $box = I $m 'GetPartBox' $true } catch { $box = $null } }
        $maxmm = if ($box) { 1000 * [Math]::Max([Math]::Max($box[3] - $box[0], $box[4] - $box[1]), $box[5] - $box[2]) } else { 240 }
        $sc = Olcek $maxmm
        $drw = I $sw 'NewDocument' $DrwTpl 8 ([double]0.42) ([double]0.297)
        if (-not $drw) { throw 'resim belgesi olusmadi' }
        # gorunusler: on (*On), sag uc gorunusu (*Sag), izometrik - model gorunus adlari dile gore degistiginden siradan alinir
        $names = @(I $m 'GetModelViewNames')
        $sec = @($names[0], ($names | Where-Object { $_ -match '^\*Sa' } | Select-Object -First 1),
                 ($names | Where-Object { $_ -match 'zometrik|Isometric' } | Select-Object -First 1))
        $views = @()
        foreach ($nm in $sec) {
            $vw = I $drw 'CreateDrawViewFromModelView3' $f.FullName $nm ([double]0.1) ([double]0.1) ([double]0)
            if ($vw) { $views += $vw }
        }
        if ($views.Count -lt 2) { throw "gorunusler olusmadi ($($sec -join ','))" }
        $k = $views.Count
        $g = 0.02; $x0 = 0.03; $y0 = 0.05
        for ($deneme = 0; $deneme -lt 5; $deneme++) {
            foreach ($vw in $views) { S $vw 'ScaleDecimal' ([double]$sc) }
            [void](I $drw 'ForceRebuild3' $false)
            $o = @($views | ForEach-Object { $ol = I $_ 'GetOutline'; , @(($ol[2] - $ol[0]), ($ol[3] - $ol[1])) })
            $w = $o[0][0] + $g + $o[1][0]; $h = [Math]::Max($o[0][1], $o[1][1]) + $(if ($k -gt 2) { $g + $o[2][1] } else { 0 })
            if ($w -le 0.38 -and $h -le 0.225) { break }
            $std = @(2.0, 1.5, 1.0, 0.75, 0.5, 0.4, 0.3, 0.25) | Where-Object { $_ -lt $sc - 1e-6 }
            $sc = $std | Where-Object { $_ -le $sc * [Math]::Min(0.38 / $w, 0.225 / $h) } | Select-Object -First 1
            if (-not $sc) { $sc = 0.25 }
        }
        $hm = [Math]::Max($o[0][1], $o[1][1])
        S $views[0] 'Position' ([double[]]@(($x0 + $o[0][0] / 2), ($y0 + $hm / 2)))
        S $views[1] 'Position' ([double[]]@(($x0 + $o[0][0] + $g + $o[1][0] / 2), ($y0 + $hm / 2)))
        if ($k -gt 2) { S $views[2] 'Position' ([double[]]@(($x0 + $o[2][0] / 2), ($y0 + $hm + $g + $o[2][1] / 2))) }
        $txt = "$($BILGI[$ad])  |  olcek $sc : 1  |  mm  |  3. aci izdusumu"
        try { [void](I $drw 'CreateText2' $txt ([double]0.02) ([double]0.022) ([double]0) ([double]0.0035) ([double]0)) } catch {}
        [void](I $drw 'ForceRebuild3' $false)
        [void](I $drw 'ViewZoomtofit2')
        $p = Join-Path $dst "$ad.SLDDRW"; if (Test-Path $p) { Remove-Item $p -Force }
        [void](I $drw 'SaveAs3' $p 0 1)
        $pdf = Join-Path $dst "$ad.pdf"; if (Test-Path $pdf) { Remove-Item $pdf -Force }
        [void](I $drw 'SaveAs3' $pdf 0 1)
        Log ("resim: {0} (olcek {1}, {2} gorunus) pdf={3}" -f $ad, $sc, $k, (Test-Path $pdf))
        Close-All
    } catch {
        Log "resim HATA ($ad): $($_.Exception.Message)"
        Close-All
    }
}
