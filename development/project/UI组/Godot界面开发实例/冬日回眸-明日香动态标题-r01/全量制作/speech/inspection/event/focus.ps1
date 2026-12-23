# Read only. The signed source window stays in memory. No viewport data written.
[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][int]$N,
 [Parameter(Mandatory=$true)][int]$Trial,
 [ValidateRange(1,4)][int]$Zoom=1,
 [string]$Indices=''
)
$ErrorActionPreference='Stop'
$box=@{
 5=@(284,167,72,94)
 6=@(285,175,72,94)
 20=@(50,116,77,92)
 39=@(163,90,69,80)
 58=@(34,104,79,88)
 185=@(35,63,82,98)
}
if(!$box.ContainsKey($N)){throw 'Select a reviewed sample'}
$h='临时\Wingless-FullMotion-20261219\speech\inspection\event'
$film=@(Get-Content -LiteralPath (Join-Path $h ('series-r{0:d2}.jsonl' -f $Trial)) -Encoding utf8 |ForEach-Object {$_|ConvertFrom-Json -Depth 20}|Where-Object {$_.n -eq $N -and $_.person -eq 0})
if($film.Count -ne 1){throw 'Wrong series'}
$sw=$film[0].window[2]
$sh=$film[0].window[3]
$seq=@(0..29)
if($Indices) {$seq=@($Indices -split '[ ,]+'|ForEach-Object {[int]$_})}
$cols=[Math]::Min(6,$seq.Count)
$x,$y,$w,$height=$box[$N]
if($x+$w -gt $sw -or $y+$height -gt $sh){throw 'Invalid review region'}
$raw=& (Join-Path $PSScriptRoot 'cycle.ps1') -N $N -Trial $Trial -Indices $Indices -Cols $cols -Width $sw -ResultText
$bytes=[System.IO.MemoryStream]::new([Convert]::FromBase64String($raw),$false)
$img=[System.Drawing.Image]::FromStream($bytes)
$dx=$w*$Zoom+2
$dy=$height*$Zoom+20
$output=[System.Drawing.Bitmap]::new([int]($cols*$dx),[int]([Math]::Ceiling($seq.Count/$cols)*$dy))
$g=[System.Drawing.Graphics]::FromImage($output)
$font=[System.Drawing.Font]::new('Consolas',9)
$result=[System.IO.MemoryStream]::new()
try {
 $g.Clear([System.Drawing.Color]::FromArgb(26,30,39))
 $g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
 $g.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::Half
 for($k=0;$k -lt $seq.Count;$k++){
  $j=$k%$cols
  $i=[int][Math]::Floor($k/$cols)
  $src=[System.Drawing.Rectangle]::new(($j*($sw+2)+$x),($i*($sh+20)+18+$y),$w,$height)
  $dst=[System.Drawing.Rectangle]::new(($j*$dx),($i*$dy+18),($w*$Zoom),($height*$Zoom))
  $label='{0}/{1:d2}' -f $N,$seq[$k]
  $g.DrawString($label,$font,[System.Drawing.Brushes]::White,[single]($j*$dx),[single]($i*$dy))
  $g.DrawImage($img,$dst,$src,[System.Drawing.GraphicsUnit]::Pixel)
 }
 $output.Save($result,[System.Drawing.Imaging.ImageFormat]::Png)
 [Console]::Write([Convert]::ToBase64String($result.ToArray()))
}finally{$result.Dispose();$font.Dispose();$g.Dispose();$output.Dispose();$img.Dispose();$bytes.Dispose()}
