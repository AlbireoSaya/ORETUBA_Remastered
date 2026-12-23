[CmdletBinding()]
param([Parameter(Mandatory=$true)][ValidateSet('yuu02','yuu02m')][string]$Name,
    [ValidateSet(520,850,925,1800,3700,5500)][int]$At=3700)
$ErrorActionPreference='Stop'
$root=Get-Item -LiteralPath $PSScriptRoot
for ($i=0;$i -lt 9;$i++) {$root=$root.Parent}
$folder=Join-Path $root.FullName '临时/Wingless-FullMotion-20261219/speech/release/arch01'
$check=(Get-FileHash -LiteralPath (Join-Path $folder 'result.json')).Hash
if ($check -ne '31e9015564189cea84e7144d872ac3b4bcfcdd32badef860804aa0a3e5eb4537') {throw 'Check the capture release'}
$approved=(Get-Content -LiteralPath (Join-Path $folder 'probe.json') -Raw -Encoding UTF8 | ConvertFrom-Json -Depth 24).details.arch
if (!$approved.ok -or $approved.errors.Count) {throw 'Bad arch capture'}
$ref=if ($Name -eq 'yuu02') {'yuu02c'} else {'yuu02a'}
Add-Type -AssemblyName System.Drawing
$buf=[IO.MemoryStream]::new()
$view=[Drawing.Bitmap]::new(1040,424)
$surface=[Drawing.Graphics]::FromImage($view)
try {
    $surface.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
    $surface.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::Half
    $base=0
    foreach ($id in @($Name,$ref)) {
        $file="arch-$id-$At.png"
        $path=Join-Path $folder $file
        if ((Get-FileHash -LiteralPath $path).Hash -ne $approved.saved.$file) {throw "Unsigned image $file"}
        $im=[Drawing.Image]::FromFile($path)
        try {
            if ($im.Width -ne 346 -or $im.Height -ne 100) {throw 'Capture size'}
            $surface.DrawImage($im,[Drawing.Rectangle]::new(0,$base,1040,212),[Drawing.Rectangle]::new(30,21,260,53),[Drawing.GraphicsUnit]::Pixel)
        } finally {$im.Dispose()}
        $base+=212
    }
    $view.Save($buf,[Drawing.Imaging.ImageFormat]::Png)
    [Convert]::ToBase64String($buf.ToArray())
} finally {
    $buf.Dispose()
    $surface.Dispose()
    $view.Dispose()
}
