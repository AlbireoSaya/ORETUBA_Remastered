param(
    [Parameter(Mandatory)][string]$Revision,
    [Parameter(Mandatory)][ValidateSet("reading","menus","gallery")][string]$Sheet,
    [Parameter(Mandatory)][string[]]$Cases
)
$ErrorActionPreference="Stop"
Add-Type -AssemblyName System.Drawing
if ($Revision -notmatch '^[a-z0-9-]+$' -or $Cases.Count -ne 6) {throw 'Supply six proof frames and a revision'}
$Root=(Resolve-Path -LiteralPath '临时\翼重制攻坚-20261212\B2\release').Path
$Destination=Join-Path $Root "$Revision\$Sheet.png"
if(Test-Path -LiteralPath $Destination){throw 'Existing contact sheet'}
$Canvas=[Drawing.Bitmap]::new(1920,960)
$Drawing=[Drawing.Graphics]::FromImage($Canvas)
try {
    $Drawing.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $Drawing.Clear([Drawing.Color]::FromArgb(27,37,54))
    for($i=0;$i -lt 6;$i++){
        $Key=$Cases[$i]
        if ($Key -notmatch '^[a-z0-9-]+/[a-z0-9_-]+$'){throw "Invalid frame $Key"}
        $Pair=$Key.Split('/')
        $Frame=@(Get-ChildItem -Path (Join-Path $Root "tests\$($Pair[0])\*\$($Pair[1]).png") -File)
        if($Frame.Count -ne 1){throw "No unique frame $Key"}
        $Picture=[Drawing.Image]::FromFile($Frame[0].FullName)
        try {
            $Scale=[math]::Min(640/$Picture.Width,480/$Picture.Height)
            $Width=[int]($Picture.Width*$Scale)
            $Height=[int]($Picture.Height*$Scale)
            $X=[int](640*($i%3)+(640-$Width)/2)
            $Y=[int](480*[math]::Floor($i/3)+(480-$Height)/2)
            $Drawing.DrawImage($Picture,$X,$Y,$Width,$Height)
        } finally {$Picture.Dispose()}
    }
    $Canvas.Save($Destination,[Drawing.Imaging.ImageFormat]::Png)
} finally {$Drawing.Dispose();$Canvas.Dispose()}
Get-FileHash -LiteralPath $Destination | Select-Object Hash,Path
