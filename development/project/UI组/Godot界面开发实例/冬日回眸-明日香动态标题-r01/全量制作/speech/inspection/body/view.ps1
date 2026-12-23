# Signed, read-only two-phase body frame viewer. No images are saved.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateRange(1,341)][int]$Start,
    [ValidateRange(1,3)][int]$Count=1,
    [ValidateSet('list','pair','full')][string]$Mode='pair',
    [ValidateRange(420,840)][int]$Width=588,
    [ValidateSet(850,3700)][int]$At=3700
)
$ErrorActionPreference='Stop'
$plans=@(
    'bea998b347cc428cddee836d26da5ad89b609b4cdb5ca0586ce03bdfb7d4648d',
    '0a2f7c21f55d4de928fb419299b85e63f3731f8db55fc50a154fc22f8fd1e0c4',
    '805f4af4f50d4a87824c877bbc913ba6243cdec29f44431440a6245b62cb4635',
    '4df02379558c8a0db6e7fe77a0bc5b76c6d1c3cd9cf798ce0f6a580db0247bad',
    'b4039f753ea134b2c47bb8a7c56c731b8bb27283f029a6de2b4d2f1cb30d9bee'
)
$part=[Math]::Max(1,[int][Math]::Ceiling(($Start-1)/68.0))
$manifest=Join-Path $PSScriptRoot ('sight/{0:D2}.json' -f $part)
if ((Get-FileHash -LiteralPath $manifest).Hash -ne $plans[$part-1]) {throw 'Unsigned navigation'}
$nav=Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json -Depth 24
$root=Get-Item -LiteralPath $PSScriptRoot
for ($i=0;$i -lt 9;$i++) {$root=$root.Parent}
$proof=Join-Path $root.FullName $nav.root
$last=$Start+$Count-1
if ($last -gt $nav.rows[-1].n -or ($Mode -eq 'full' -and $Count -ne 1)) {throw 'Outside this assignment'}
$verified=@{}
$paths=@()
$labels=@()
function Get-ActorShotHash([string]$Run,[string]$Name) {
    if (-not $verified.ContainsKey($Run)) {
        $folder=Join-Path $proof $Run
        $verdict=Join-Path $folder 'result.json'
        if (-not (Test-Path -LiteralPath $verdict)) {return ''}
        $finished=Get-Content -LiteralPath $verdict -Raw -Encoding utf8|ConvertFrom-Json -Depth 24
        $report=Get-Content -LiteralPath (Join-Path $folder 'probe.json') -Raw -Encoding utf8|ConvertFrom-Json -Depth 24
        $actual=Get-Content -LiteralPath (Join-Path $folder 'actual.json') -Raw -Encoding utf8|ConvertFrom-Json -Depth 24
        if ($finished.errors.Count -or $finished.terminal.returncode -ne 0 -or -not $finished.source_unchanged -or
            -not $finished.terminal.cleanup_ok -or -not $finished.terminal.desktop_closed -or $report.errors.Count -or
            $report.window[0] -ne 1440 -or $report.window[1] -ne 1080 -or
            $actual.assets -cne '71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84') {throw "Failed run $Run"}
        if ($Run -eq 'parts03') {
            if ($actual.helpers.'inspection/body/coverage.gd' -cne '90510794c822c68bf4bdd2077ae53468c86466759c1144d21b28ac22bec4766a') {throw 'Coverage selector changed'}
        }
        if ($Run -in @('parts02','parts03')) {
            $runData=$report.details.landmarks
            if ((Get-FileHash -LiteralPath (Join-Path $folder 'landmarks.jsonl')).Hash -ne $runData.marks) {throw "Unsealed marks $Run"}
        } elseif ($Run -eq 'peaks01') {$runData=$report.details.peaks} else {$runData=$report.details.edges}
        if (-not $runData.ok -or $runData.errors.Count -or $runData.failures.Count) {throw "Bad proof $Run"}
        $verified[$Run]=$runData.saved
    }
    $digest=$verified[$Run].$Name
    if ($digest -cnotmatch '^[0-9a-f]{64}$') {throw "Image not recorded $Run/$Name"}
    return $digest
}
foreach ($n in $Start..$last) {
    $r=$nav.rows[$n-$nav.rows[0].n]
    if ($r.n -ne $n -or $r.id -cnotmatch '^portrait:[a-z0-9_]+$') {throw "ID mismatch $n"}
    $label='#'+$n+' '+$r.id
    $labels+=$label
    $ready=$true
    $id=$r.id.Substring(9)
    for ($j=0;$j -lt 2;$j++) {
        $ms=@(850,3700)[$j]
        $p=$r.frames[$j].Split('/')
        if ($p.Count -ne 2 -or $p[0] -notin @('parts02','parts03','peaks01','edges01') -or
            $p[1] -cne "body-$id-$ms.png") {throw "Frame identity mismatch $n"}
        $digest=Get-ActorShotHash $p[0] $p[1]
        if (-not $digest) {
            $ready=$false
            if ($Mode -ne 'list') {throw "Waiting for a signed frame $n"}
            continue
        }
        $file=Join-Path $proof $r.frames[$j]
        if ((Get-FileHash -LiteralPath $file).Hash -ne $digest) {throw "Image mismatch $n"}
        if ($Mode -ne 'full' -or $At -eq $ms) {$paths+=$file}
    }
    if ($Mode -eq 'list') {
        [pscustomobject]@{n=$n;id=$r.id;ready=$ready;actor=$r.actor;camera=$r.camera;outfit=$r.outfit;pose=$r.pose} | ConvertTo-Json -Compress
    }
}
if ($Mode -eq 'list') {return}
if ($Mode -eq 'full') {
    [Convert]::ToBase64String([IO.File]::ReadAllBytes($paths[0]))
    return
}
Add-Type -AssemblyName System.Drawing
$h=[int]($Width*0.75)
$view=[Drawing.Bitmap]::new(2*$Width,$Count*($h+26))
$surface=[Drawing.Graphics]::FromImage($view)
$font=[Drawing.Font]::new('Consolas',13.0,[Drawing.FontStyle]::Bold)
$buf=[IO.MemoryStream]::new()
try {
    $surface.Clear([Drawing.Color]::FromArgb(12,19,27))
    $surface.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    for ($i=0;$i -lt $paths.Count;$i++) {
        $row=[int][Math]::Floor($i/2)
        $x=($i%2)*$Width
        $y=$row*($h+26)
        $title=$labels[$row]+'   '+@('0.85 s','3.70 s')[$i%2]
        $surface.DrawString($title,$font,[Drawing.Brushes]::White,$x+5,$y+2)
        $im=[Drawing.Image]::FromFile($paths[$i])
        try {
            if ($im.Width -ne 1440 -or $im.Height -ne 1080) {throw 'Wrong capture size'}
            $surface.DrawImage($im,[Drawing.Rectangle]::new($x,$y+26,$Width,$h))
        } finally {$im.Dispose()}
    }
    $view.Save($buf,[Drawing.Imaging.ImageFormat]::Png)
    [Convert]::ToBase64String($buf.ToArray())
} finally {
    $font.Dispose()
    $surface.Dispose()
    $view.Dispose()
    $buf.Dispose()
}
