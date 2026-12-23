param(
    [Parameter(Mandatory)][string]$Run,
    [Parameter(Mandatory)][string]$Subject,
    [string]$Frames = "art0,auto0,auto5,auto6,auto7,auto8,auto15,auto16,auto17,auto18,B6,B17",
    [int]$Eye = -1,
    [int]$Columns = 4,
    [int]$Scale = 100
)
# Native crops from the hashed live receipts. Construct the viewing surface only
# in memory and write its bytes only to the caller's standard output.
$ErrorActionPreference='Stop'
if($Run -notmatch '^stageblink\w+$'){throw 'run'}
$here=Get-Item -LiteralPath $PSScriptRoot
while($here -and -not (Test-Path -LiteralPath (Join-Path $here.FullName 'Galgame.md'))){$here=$here.Parent}
$h=Join-Path $here.FullName '临时/Wingless-FullMotion-20261219/speech'
$t=Join-Path $h "inspection/stage/blink-lines/$Run"
$dir=Join-Path $h "release/$Run"
$env:TMP=$env:TEMP=$t
Add-Type -AssemblyName System.Drawing
$manifest=Join-Path $dir "stageblink.jsonl"
$metrics=Get-Content -LiteralPath (Join-Path $t 'metrics.json') -Raw -Encoding utf8|ConvertFrom-Json
if((Get-FileHash -LiteralPath $manifest).Hash -ne $metrics.stageblink_sha256){throw 'changed index'}
$view=Get-Content -LiteralPath (Join-Path $t 'rois.json') -Raw -Encoding utf8|ConvertFrom-Json
if($null -eq $view.$Subject){throw 'subject'}
$want=$Frames.Split(',')
$paths=@()
foreach($id in $want){
    if($id -notmatch '^(auto|B|joy|wake|art)([0-9]{1,2})$'){throw $id}
    $head=$Subject
    if($Subject.StartsWith('room-') -and $Matches[1] -eq 'art'){$head='room'}
    $paths+=('{0}-{1}-{2:00}.png' -f $head,$Matches[1],[int]$Matches[2])
}
$chosen=@{}
foreach($raw in [System.IO.File]::ReadLines($manifest)){
    if($raw.Contains('"'+$Subject+'-') -or $raw.Contains('"room-art-')){
        $r=$raw|ConvertFrom-Json
        if($paths -contains $r.file){$chosen[$r.file]=$r}
    }
}
$rois=$view.$Subject
if($Eye -ge 0){$rois=,@($rois[$Eye])}
$sw=0
$sh=0
foreach($box in $rois){$sw+=[int]$box[2]+1;$sh=[math]::Max($sh,[int]$box[3])}
$tileW=[int][math]::Ceiling($sw*$Scale/100)
$tileH=[int][math]::Ceiling($sh*$Scale/100)
$Columns=[math]::Min($Columns,$paths.Count)
$cols=$Columns*($tileW+2)
$rows=[int][math]::Ceiling($paths.Count/$Columns)*($tileH+2)
if($cols*$rows -gt 500000){throw 'use a smaller group'}
$surface=[System.Drawing.Bitmap]::new($cols,$rows,[System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g=[System.Drawing.Graphics]::FromImage($surface)
$g.Clear([System.Drawing.Color]::FromArgb(60,65,70))
$g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBilinear
if($Scale -ge 100){$g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor}
$g.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::Half
for($i=0;$i -lt $paths.Count;$i++){
    $f=$paths[$i]
    $src=Join-Path $dir $f
    if((Get-FileHash -LiteralPath $src).Hash -ne $chosen[$f].sha256){throw $f}
    $img=[System.Drawing.Bitmap]::new($src)
    $tx=($i%$Columns)*($tileW+2)
    $ty=[int][math]::Floor($i/$Columns)*($tileH+2)
    foreach($b in $rois){
        $x=[int]$b[0];$y=[int]$b[1];$w=[int]$b[2];$ht=[int]$b[3]
        if($f.StartsWith('room-art-')){
            $x=[int][math]::Round(($x+566-291.36)/.94-300)
            $y=[int][math]::Round(($y+176-63.92)/.94-144)
            $w=[int][math]::Round($w/.94)
            $ht=[int][math]::Round($ht/.94)
        }
        $dw=[int][math]::Round($b[2]*$Scale/100)
        $dh=[int][math]::Round($b[3]*$Scale/100)
        $rect=[System.Drawing.Rectangle]::new($tx,($ty+[int](($tileH-$dh)/2)),$dw,$dh)
        $g.DrawImage($img,$rect,$x,$y,$w,$ht,[System.Drawing.GraphicsUnit]::Pixel)
        $tx+=$dw+1
    }
    $img.Dispose()
}
$stream=[System.IO.MemoryStream]::new()
$surface.Save($stream,[System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$surface.Dispose()
[Console]::Write([Convert]::ToBase64String($stream.ToArray()))
$stream.Dispose()
