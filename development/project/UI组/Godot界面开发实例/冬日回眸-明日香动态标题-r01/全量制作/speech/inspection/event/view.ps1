# Review window. Only signed game frame captures, with no temporary pictures or screenshots.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateRange(1,242)][int]$Start,
    [ValidateRange(1,24)][int]$Count=1,
    [ValidateSet('all','motion','eyes','list')][string]$Mode='all',
    [ValidateRange(120,1440)][int]$Width=400,
    [string]$Tags='',
    [string]$Crop='',
    [int]$Actor=-1,
    [ValidateRange(0,99)][int]$Trial=0,
    [string]$Pick='',
    [switch]$Stress
)
$ErrorActionPreference='Stop'
function Assert-EventEvidence([string]$Folder) {
    $state=Get-Content -LiteralPath (Join-Path $Folder 'result.json') -Raw -Encoding utf8|ConvertFrom-Json -Depth 32
    $t=$state.terminal
    $inputRun=Get-Content -LiteralPath (Join-Path $Folder 'actual.json') -Raw -Encoding utf8|ConvertFrom-Json -Depth 32
    if ($null -eq $state.errors -or $state.errors.Count -ne 0 -or $state.source_unchanged -ne $true -or $state.samples -lt 1 -or
        $t.terminal_status -cne 'exited' -or $t.returncode -ne 0 -or $t.timed_out -ne $false -or $t.cleanup_ok -ne $true -or
        $t.desktop_mode -cne 'private' -or $t.desktop_closed -ne $true -or $t.desktop_handle_closed -ne $true -or
        $null -ne $t.launch_error -or $null -eq $t.errors -or $t.errors.Count -ne 0 -or $null -eq $t.observer_errors -or $t.observer_errors.Count -ne 0) {
        throw 'Unsuccessful guarded trial or incomplete private desktop cleanup'
    }
    $base=@{
        'motion/cg/index.json'='93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d'
        'motion/cg/stage.gd'='b726c8103e83b9332b8738d767aa3f0b5bd21a8f80af0c51be10402a32cde475'
        'motion/cg/surface.gd'='5b9d22b494a4a499102bb26698996b7b36c15c17df9b02a399621853a6fd3734'
        'motion/cg/paper.gdshader'='3b0bfa7ea32fc01e22ad263ac67859c8752d43a08fdc938e3eb4aa46762202e7'
    }
    foreach($key in $base.Keys) {
        $hash=$base[$key]
        if ($key -in 'motion/cg/paper.gdshader','motion/cg/surface.gd' -and $inputRun.overlay.overlay.$key) {$hash=$inputRun.overlay.overlay.$key}
        if ($state.after.$key -cne $hash) {throw "Changed test code at $key"}
    }
    if ($inputRun.assets -cne '71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84' -or
        $inputRun.baseline -cne '26618c598742bd5235111f607912e5308b2bb45683e8fe935cf70cb568864f9a' -or
        $inputRun.guard -cne '71bd298bde930a0516de05b5403f1179a5b9874346136a4927eb9866632181b3') {throw 'Different source scope'}
}
$root=(Get-Item -LiteralPath $PSScriptRoot)
for($i=0;$i -lt 9;$i++) { $root=$root.Parent }
$captures=Join-Path $root.FullName '临时\Wingless-FullMotion-20261219\speech\release'
$nav=Join-Path $PSScriptRoot 'agenda.jsonl'
if ((Get-FileHash -LiteralPath $nav).Hash -ne 'b3dc6344b3321cb7e929e50cdf45a5561844da8a59de95421dc649ac33008578') {throw 'Unsigned navigation'}
if ($Start+$Count-1 -gt 242) { throw 'Range exceeds package' }
$plan=@(Get-Content -LiteralPath $nav -Encoding utf8 | ForEach-Object { $_ | ConvertFrom-Json -Depth 20 })
$found=@{}
$originals=@{}
$wanted=@($Start..($Start+$Count-1))
if ($Pick) {
    $wanted=@($Pick -split '[ ,]+'|ForEach-Object {[int]$_})
    if ($wanted.Count -gt 24 -or [Math]::Min(0,[int](($wanted|Measure-Object -Minimum).Minimum)-1) -lt 0 -or
       ($wanted|Measure-Object -Maximum).Maximum -gt 242){throw 'Bad Pick list'}
}
$pattern=if ($Trial) {'eventtrial{0:d2}' -f $Trial} else {''}
foreach($folder in (Get-ChildItem -LiteralPath $captures -Directory -Filter 'event*' | Sort-Object Name)) {
    $candidate=$Trial -and ($folder.Name -ceq $pattern)
    if(-not $candidate -and $folder.Name -notmatch '^events0[1-5]$') {continue}
    $manifest=Join-Path $folder.FullName 'event.jsonl'
    $evidence=Join-Path $folder.FullName 'probe.json'
    if(-not (Test-Path -LiteralPath $manifest) -or -not (Test-Path -LiteralPath $evidence)) {continue}
    Assert-EventEvidence $folder.FullName
    $doc=Get-Content -LiteralPath $evidence -Raw -Encoding utf8 | ConvertFrom-Json -Depth 26
    $signed=$doc.details.event
    if ($doc.errors.Count -ne 0 -or $signed.failures.Count -ne 0 -or ($doc.window -join ',') -ne '1440,1080' -or
        $signed.shots -ne @($doc.records.PSObject.Properties).Count) {throw 'Incomplete viewport record'}
    if(-not $signed.ok -or $signed.cards -cne '93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d' -or
        $signed.order -cne 'ec55609d2ae803207245d485d4b501d267513400b01373fef1e2a8ff7a5346ab' -or
        (Get-FileHash -LiteralPath $manifest).Hash -ne $signed.manifest){throw 'Bad event capture manifest'}
    if (-not $Pick -and -not $candidate -and ($Start+$Count-1 -lt $signed.begin -or $Start -ge ($signed.begin+$signed.count))) {continue}
    foreach($text in [System.IO.File]::ReadLines($manifest)){
        if (-not $text.EndsWith('}')) { continue }
        $match=[regex]::Match($text,',"n":([0-9]+),')
        if (-not $match.Success) { continue }
        $num=[int]$match.Groups[1].Value
        if ($num -notin $wanted) {continue}
        $item=ConvertFrom-Json -InputObject $text -Depth 24
        $spec=$plan[$num-1]
        if ($item.id -cne $spec.id -or $item.n -ne $spec.n -or $item.sha256 -cne $spec.sha256 -or
            $item.eyes -ne $spec.eyes -or $item.people -ne $spec.people -or $item.failures.Count -ne 0) {throw "Capture not accepted at $num"}
        $set=if ($candidate) {$found} else {$originals}
        if ($set.ContainsKey($num)) {throw "Ambiguous capture at $num"}
        $set[$num]=@{dir=$folder.FullName;row=$item;spec=$spec}
    }
}
if (-not $Trial) {$found=$originals}
if ($Stress) {
    if ($Trial) {throw 'Stress and Trial are separate evidence sets'}
    $signedDir=Join-Path $captures 'eventstress01'
    Assert-EventEvidence $signedDir
    $evidence=Get-Content -LiteralPath (Join-Path $signedDir 'probe.json') -Raw -Encoding utf8|ConvertFrom-Json -Depth 24
    $run=$evidence.details.stress
    if ($evidence.errors.Count -ne 0 -or $run.failures.Count -ne 0 -or -not $run.ok -or $run.cards -cne '93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d' -or
        $run.order -cne 'ec55609d2ae803207245d485d4b501d267513400b01373fef1e2a8ff7a5346ab' -or
        $run.shader -cne '3b0bfa7ea32fc01e22ad263ac67859c8752d43a08fdc938e3eb4aa46762202e7') {throw 'Bad stress evidence'}
}
$lines=[System.Collections.Generic.List[object]]::new()
$imgW=0
$imgH=0
foreach($num in $wanted) {
    $spec=$plan[$num-1]
    $sel=$found[$num]
    if ($Mode -eq 'list') {
        if ($num -eq 214) {$spec.hint='手握蓝色纸卷，另一只手落在纸面。'}
        [pscustomobject]@{n=$num;id=$spec.id;ready=($null -ne $sel);actor=$spec.actor;people=$spec.people;eyes=$spec.eyes;tags=($spec.tags -join ' ');hint=$spec.hint} | ConvertTo-Json -Compress
        continue
    }
    if ($null -eq $sel) {throw "Not captured yet at $num"}
    $columns=@($spec.tags)
    if ($Stress) {$columns=@('art','early','peak','later')}
    if ($Mode -eq 'motion') {$columns=@($columns|Where-Object {$_ -in 'art','low','high'})}
    if ($Mode -eq 'eyes') {$columns=@('high','half','shut')}
    if ($Tags) {$columns=@($Tags -split '[ ,]+' | Where-Object {$_})}
    $windows=@([pscustomobject]@{box=@(0,0,1440,1080);person=-1})
    if ($Mode -eq 'eyes') {$windows=@($spec.windows|Where-Object {$Actor -lt 0 -or $_.person -eq $Actor})}
    if ($Crop) {
        $coords=@($Crop -split '[ ,]+' | ForEach-Object {[int]$_})
        if ($coords.Count -ne 4) {throw 'Crop requires x,y,w,h'}
        $windows=@([pscustomobject]@{box=@($coords[0],$coords[1],($coords[0]+$coords[2]),($coords[1]+$coords[3]));person=-1})
    }
    foreach($window in $windows){
        $left,$top,$right,$bottom=$window.box
        if ($left -lt 0 -or $top -lt 0 -or $right -gt 1440 -or $bottom -gt 1080 -or $right -le $left -or $bottom -le $top){throw 'Crop outside viewport'}
        $src=[System.Drawing.Rectangle]::new($left,$top,($right-$left),($bottom-$top))
        $height=[int][Math]::Round($Width*$src.Height/$src.Width)
        $lines.Add(@{num=$num;tags=$columns;actor=$window.person;sel=$sel;src=$src;h=$height})
        $imgW=[Math]::Max($imgW,[int](($Width+2)*$columns.Count))
        $imgH+=$height+22
    }
}
if ($Mode -eq 'list') {return}
if ($lines.Count -eq 0) {throw 'No animated eyes in this range'}
if ($imgW -gt 5700 -or $imgH -gt 7000 -or $imgW*$imgH -gt 15000000) {throw 'Reduce Count or Width'}
Add-Type -AssemblyName System.Drawing
$canvas=[System.Drawing.Bitmap]::new($imgW,$imgH)
$graphics=[System.Drawing.Graphics]::FromImage($canvas)
$font=[System.Drawing.Font]::new('Consolas',10)
$memory=[System.IO.MemoryStream]::new()
try {
    $graphics.Clear([System.Drawing.Color]::FromArgb(35,37,41))
    $graphics.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::Half
    $y=0
    foreach($line in $lines){
        $x=0
        foreach($display in $line.tags){
            $tag=$display -replace '^old_',''
            $stressFrame=$Stress -and $tag -in 'early','before','peak','after','later'
            $choice=$line.sel
            $bodyTrial=($Trial -ge 5 -and $line.num -eq 214)
            $bodyPhase=$bodyTrial -and $tag -in 'early','before','peak','after','later','first','second','repeat'
            $baseline=$originals[$line.num]
            $shot=$choice.row.frames.$tag
            if ($Trial -and ($display -cmatch '^old_' -or $shot.reuse -or ($tag -in 'art','low','high' -and -not $shot.file))) {
                $choice=$originals[$line.num]
                if ($null -eq $choice -or $choice.row.frames.art.rgb -cne $line.sel.row.frames.art.rgb) {throw 'New and baseline art differ'}
                if ($display -cnotmatch '^old_' -and $choice.row.frames.$tag.rgb -cne $shot.rgb) {throw 'Reuse mismatch'}
            }
            if ($tag -cnotin $line.sel.spec.tags -and -not $stressFrame -and -not $bodyPhase) {throw "No approved $tag frame for $($line.num)"}
            $capture=$choice.row.frames.$tag
            $basename='ev-{0:d3}-{1}.png' -f $line.num,$tag
            $sizeX=1440
            $sizeY=1080
            $source=$line.src
            if ($stressFrame) {
                $subject=$line.sel.spec.id
                $measures=$run.measurements.$subject
                $label='stress-{0:d3}-{1}' -f $line.num,$tag
                $capture=$measures.phases.$tag
                if ($measures.n -ne $line.num -or $measures.sha256 -cne $line.sel.spec.sha256 -or
                    $measures.phases.art.rgb -cne $line.sel.row.frames.art.rgb -or
                    $capture.id -cne $subject -or $capture.png -cne $evidence.records.$label.png) {throw 'Wrong stress sample'}
                $file=Join-Path $signedDir ($label+'.png')
            } else {
                if ($capture.windows) {
                    if ($line.actor -lt 0 -or $tag -notin 'half','shut') {throw 'Use -Mode eyes for native sparse captures'}
                    $windows=@($capture.windows|Where-Object {$_.person -eq $line.actor})
                    $r=$line.src
                    if ($windows.Count -ne 1 -or ($windows[0].rect -join ',') -ne (@($r.X,$r.Y,$r.Width,$r.Height) -join ',') -or
                        $windows[0].id -cne $line.sel.spec.id -or $windows[0].n -ne $line.num -or $windows[0].tag -cne $tag) {throw 'Mismatched window'}
                    $capture=$windows[0]
                    $basename='ev-{0:d3}-{1}-p{2}.png' -f $line.num,$tag,$line.actor
                    $sizeX=$r.Width
                    $sizeY=$r.Height
                    $source=[System.Drawing.Rectangle]::new(0,0,$sizeX,$sizeY)
                }
                if ($capture.file -cne $basename) {throw 'Unexpected capture name'}
                $file=Join-Path $choice.dir $basename
            }
            $bytes=[System.IO.File]::ReadAllBytes($file)
            $sha=[Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($bytes))
            if($sha -ne $capture.png) {throw "PNG checksum at $basename"}
            $stream=[System.IO.MemoryStream]::new($bytes,$false)
            $frame=[System.Drawing.Image]::FromStream($stream)
            try {
                if ($frame.Width -ne $sizeX -or $frame.Height -ne $sizeY) {throw 'Viewport size'}
                $dest=[System.Drawing.Rectangle]::new($x,($y+21),$Width,$line.h)
                $graphics.DrawImage($frame,$dest,$source,[System.Drawing.GraphicsUnit]::Pixel)
                $title="$($line.num) $($line.sel.spec.id) $display"
                if ($line.actor -ge 0) {$title+=" #$($line.actor)"}
                if ($Trial -and $choice.dir -eq $line.sel.dir) {$title+=" T$Trial"}
                $graphics.DrawString($title,$font,[System.Drawing.Brushes]::White,[single]($x+1),[single]($y+1))
            } finally {$frame.Dispose();$stream.Dispose()}
            $x+=$Width+2
        }
        $y+=$line.h+22
    }
    $canvas.Save($memory,[System.Drawing.Imaging.ImageFormat]::Png)
    [Console]::Write([Convert]::ToBase64String($memory.ToArray()))
} finally {$graphics.Dispose();$font.Dispose();$canvas.Dispose();$memory.Dispose()}

