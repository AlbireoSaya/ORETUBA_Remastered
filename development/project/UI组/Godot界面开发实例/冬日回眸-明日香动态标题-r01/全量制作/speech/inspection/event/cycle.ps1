# Read only the individually signed animation samples selected by sequence.py.
[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][ValidateRange(1,242)][int]$N,
 [int]$Actor=0,
 [ValidateRange(12,99)][int]$Trial=12,
 [ValidateRange(0,29)][int]$Begin=0,
 [ValidateRange(1,30)][int]$Count=30,
 [ValidateRange(1,10)][int]$Cols=6,
 [ValidateRange(0,1000)][int]$Width=0,
 [string]$Indices='',
 [switch]$ResultText
)
$ErrorActionPreference='Stop'
$root=Get-Location
$h=Join-Path $root '临时\Wingless-FullMotion-20261219\speech'
$p=Join-Path $h 'inspection\event'
$r=('eventtrial{0:d2}' -f $Trial)
$src=Join-Path (Join-Path $h 'release') $r
$stem=Join-Path $p ('series-r{0:d2}' -f $Trial)
function Read-CycleHash([string]$file) { (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() }
function Read-CycleDoc([string]$name) { Get-Content -LiteralPath (Join-Path $src $name) -Raw -Encoding utf8| ConvertFrom-Json -Depth 32 }
$proof=Get-Content -LiteralPath ($stem+'.json') -Raw -Encoding utf8|ConvertFrom-Json -Depth 32
if ($proof.label -cne $r -or $proof.index -cne (Read-CycleHash ($stem+'.jsonl'))) { throw 'Unverified actor samples' }
foreach ($entry in @{'actual.json'=$proof.actual;'result.json'=$proof.result;'probe.json'=$proof.capture;'event.jsonl'=$proof.manifest}.GetEnumerator()) {
 if ((Read-CycleHash (Join-Path $src $entry.Key)) -cne $entry.Value) { throw 'Wrong run signature' }
}
$result=Read-CycleDoc 'result.json'
$probe=Read-CycleDoc 'probe.json'
$terminal=$result.terminal
if ($null -eq $result.errors -or $result.errors.Count -ne 0 -or $result.source_unchanged -ne $true -or
    $terminal.returncode -ne 0 -or $terminal.terminal_status -cne 'exited' -or $terminal.cleanup_ok -ne $true -or
    $terminal.timed_out -ne $false -or $terminal.desktop_mode -cne 'private' -or $terminal.desktop_closed -ne $true -or
    $terminal.desktop_handle_closed -ne $true -or $terminal.errors.Count -ne 0 -or $terminal.observer_errors.Count -ne 0 -or
    $probe.errors.Count -ne 0 -or $probe.details.event.ok -ne $true -or $probe.details.event.order -cne 'ec55609d2ae803207245d485d4b501d267513400b01373fef1e2a8ff7a5346ab' -or
    $probe.details.event.cards -cne '93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d') {throw 'Run incomplete or presentation failure'}
$films=@(Get-Content -LiteralPath ($stem+'.jsonl') -Encoding utf8 |ForEach-Object { $_|ConvertFrom-Json -Depth 20 }|Where-Object { $_.n -eq $N -and $_.person -eq $Actor })
if ($films.Count -ne 1 -or $films[0].samples.Count -ne 30) {throw 'Pick an approved actor and sample'}
$film=$films[0]
$sequence=@($Begin..($Begin+$Count-1))
if ($Indices) {$sequence=@($Indices -split '[ ,]+'|ForEach-Object {[int]$_})}
if ($sequence.Count -lt 1 -or $sequence.Count -gt 30 -or ($sequence|Measure-Object -Minimum).Minimum -lt 0 -or ($sequence|Measure-Object -Maximum).Maximum -gt 29){ throw 'Invalid tick' }
$sw=$film.window[2]
$sh=$film.window[3]
if ($Width -eq 0) {$Width=$sw}
$height=[int][Math]::Round($sh*$Width/$sw)
$cw=[Math]::Min($sequence.Count,$Cols)*($Width+2)
$ch=[int][Math]::Ceiling($sequence.Count/$Cols)*($height+20)
if (($cw*$ch) -gt 12000000) { throw 'Reduce image count' }
Add-Type -AssemblyName System.Drawing
$out=[System.Drawing.Bitmap]::new($cw,$ch)
$g=[System.Drawing.Graphics]::FromImage($out)
$font=[System.Drawing.Font]::new('Consolas',10)
$bytes=[System.IO.MemoryStream]::new()
try {
 $g.Clear([System.Drawing.Color]::FromArgb(26,30,39))
 $g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
 $g.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::Half
 $k=0
 foreach ($j in $sequence) {
  $q=$film.samples[$j]
  $key='ev-{0:d3}-cycle{1:d2}-p{2}' -f $N,$j,$Actor
  $name=$key+'.png'
  if ($q.tick -ne $j -or $q.id -cne $film.id -or $q.n -ne $N -or $q.person -ne $Actor -or $q.file -cne $name -or $probe.records.$key.png -cne $q.png) {throw 'Window does not match the requested item'}
  $raw=[System.IO.File]::ReadAllBytes((Join-Path $src $name))
  if ([Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($raw)) -ne $q.png) {throw 'Sample checksum changed'}
  $s=[System.IO.MemoryStream]::new($raw,$false)
  $view=[System.Drawing.Image]::FromStream($s)
  try {
   if ($view.Width -ne $sw -or $view.Height -ne $sh) {throw 'Window size changed'}
   $x=($k%$Cols)*($Width+2)
   $y=[int][Math]::Floor($k/$Cols)*($height+20)
   $t='R{0}  {1}#{2}  {3:d2}  {4:f1}%' -f $Trial,$N,$Actor,$j,($q.closure*100)
   if ($Width -lt 193) {$t='{0:d2} {1:f1}%' -f $j,($q.closure*100)}
   $g.DrawString($t,$font,[System.Drawing.Brushes]::White,[single]$x,[single]$y)
   if ($sw -eq $Width) {$g.DrawImageUnscaled($view,[int]$x,[int]($y+18))}
   else {$g.DrawImage($view,[System.Drawing.Rectangle]::new($x,($y+18),$Width,$height))}
  } finally { $view.Dispose();$s.Dispose() }
  $k++
 }
 $out.Save($bytes,[System.Drawing.Imaging.ImageFormat]::Png)
 if($ResultText){[Convert]::ToBase64String($bytes.ToArray())}else{[Console]::Write([Convert]::ToBase64String($bytes.ToArray()))}
} finally {$bytes.Dispose();$font.Dispose();$g.Dispose();$out.Dispose()}
