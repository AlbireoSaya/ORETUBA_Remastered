# Native read-only view. Full actor eye windows, without any crop, rescaling or files by default.
[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][ValidateSet('A','B','C','D')][string]$Batch,
 [ValidateRange(1,64)][int]$Start=1,
 [ValidateRange(1,6)][int]$Count=1,
 [ValidateRange(0,242)][int]$N=0,
 [ValidateRange(-1,7)][int]$Person=-1,
 [ValidateRange(1,3)][int]$Zoom=1,
 [ValidateRange(-1,80)][int]$Part=-1,
 [string]$Ticks=''
)
$ErrorActionPreference='Stop'
$Batch=$Batch.ToUpperInvariant()
function Get-CriticalDigest([string]$File) { (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() }
function Read-CriticalJson([string]$File) {Get-Content -LiteralPath $File -Raw -Encoding utf8 |ConvertFrom-Json -Depth 32}
$root=Get-Item -LiteralPath $PSScriptRoot
for($i=0;$i -lt 9;$i++){$root=$root.Parent}
$runs=Join-Path $root.FullName '临时\Wingless-FullMotion-20261219\speech\release'
$manifest=Join-Path $PSScriptRoot 'manifest.json'
if ((Get-CriticalDigest $manifest) -cne '0207a2ee0a665932dc0f7b5baab30c93a6e938f14f527f85e2bbe77e4d664628'){throw 'Different critical capture roster'}
$meta=Read-CriticalJson $manifest
$rows=Join-Path $PSScriptRoot ($Batch+'.jsonl')
if ((Get-CriticalDigest $rows) -cne $meta.groups.$Batch.records){throw 'Different batch list'}
$all=@(Get-Content -LiteralPath $rows -Encoding utf8|ForEach-Object { $_|ConvertFrom-Json -Depth 18 })
if($N){
 $items=@($all|Where-Object {$_.n -eq $N -and ($Person -lt 0 -or $_.person -eq $Person)})
 if(!$items.Count){throw 'No verified actor with that number'}
}else{
 if(($Start+$Count-1) -gt $all.Count){throw 'Range exceeds list'}
 $items=@($all[($Start-1)..($Start+$Count-2)])
}
$loaded=@{}
$maxw=0;$h=0
$display=@()
foreach($q in $items){
 $id=[string]$q.source
 if($q.label -cne $meta.label -or $q.group -cne $Batch -or $id -notin '15','19','20'){throw 'Invalid source'}
 if(!$loaded.ContainsKey($id)){
  $path=Join-Path $runs ('eventtrial'+$id)
  foreach($k in 'result.json','actual.json','event.jsonl','probe.json'){
   if((Get-CriticalDigest (Join-Path $path $k)) -cne $meta.runs.$id.$k){throw ('Mismatched source '+$id+'/'+$k)}
  }
  $result=Read-CriticalJson (Join-Path $path 'result.json')
  if($null -eq $result.errors -or $result.errors.Count -or !$result.source_unchanged -or
    $result.terminal.terminal_status -cne 'exited' -or $result.terminal.returncode -ne 0 -or
    !$result.terminal.cleanup_ok -or !$result.terminal.desktop_closed -or !$result.terminal.desktop_handle_closed){throw 'Unsuccessful run'}
  $loaded[$id]=$path
 }
 $chosen=@($q.samples)
 if($Ticks){
  $nums=@($Ticks -split '[, ]+'|ForEach-Object {[int]$_})
  $chosen=@($chosen|Where-Object {$_.tick -in $nums})
  if(!$chosen.Count -or $chosen.Count -ne $nums.Count){throw 'Missing requested phase'}
 }
 $sw=[int]$q.rect[2];$sh=[int]$q.rect[3]
 $maxw=[Math]::Max($maxw,($sw*$Zoom+2)*$chosen.Count)
 $display+=@{row=$q;columns=$chosen;y=$h}
 $h+=$sh*$Zoom+24
}
if($maxw*$h -gt 9000000){throw 'Use a smaller page'}
Add-Type -AssemblyName System.Drawing
$out=[System.Drawing.Bitmap]::new([int]$maxw,[int]$h,[System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g=[System.Drawing.Graphics]::FromImage($out)
$font=[System.Drawing.Font]::new('Consolas',10)
$bytes=[System.IO.MemoryStream]::new()
try{
 $g.Clear([System.Drawing.Color]::FromArgb(24,27,33))
 $g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
 $g.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::Half
 foreach($line in $display){
  $q=$line.row;$id=[string]$q.source
  $sw=[int]$q.rect[2];$sh=[int]$q.rect[3]
  $x=0;$y=[int]$line.y
  foreach($s in $line.columns){
   $name='ev-{0:d3}-cycle{1:d2}-p{2}.png' -f $q.n,$s.tick,$q.person
   if($name -cne $s.file -or $s.tick -notin $q.seen){throw 'Wrong image key'}
   $buffer=[IO.File]::ReadAllBytes((Join-Path $loaded[$id] $name))
   if([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($buffer)).ToLowerInvariant() -cne $s.png){throw 'PNG differs'}
   $s0=[IO.MemoryStream]::new($buffer,$false)
   $image=[Drawing.Image]::FromStream($s0)
   try{
    if($image.Width -ne $sw -or $image.Height -ne $sh){throw 'Wrong window size'}
    $title='{0}{1} {2}#{3} {4:d2} {5:f1}%' -f $Batch,$q.number,$q.n,$q.person,$s.tick,($s.closure*100)
    if($sw*$Zoom -lt 172){$title='{0}#{1} {2:d2}' -f $q.n,$q.person,$s.tick}
    $g.DrawString($title,$font,[Drawing.Brushes]::White,[single]$x,[single]$y)
    if($Zoom -eq 1){$g.DrawImageUnscaled($image,[int]$x,[int]($y+20))}
    else{$g.DrawImage($image,[Drawing.Rectangle]::new($x,($y+20),($sw*$Zoom),($sh*$Zoom)))}
    $x+=$sw*$Zoom+2
   }finally{$image.Dispose();$s0.Dispose()}
  }
 }
 $out.Save($bytes,[System.Drawing.Imaging.ImageFormat]::Png)
 $payload=[Convert]::ToBase64String($bytes.ToArray())
 if($Part -ge 0){
  $nchars=760000;$offset=$Part*$nchars
  if($offset -ge $payload.Length){throw 'Part exceeds length'}
  $take=[Math]::Min($nchars,($payload.Length-$offset))
  [Console]::Write(('{0}|{1}' -f [int][Math]::Ceiling($payload.Length/$nchars),$payload.Substring($offset,$take)))
 }else{[Console]::Write($payload)}
}finally{$bytes.Dispose();$font.Dispose();$g.Dispose();$out.Dispose()}
