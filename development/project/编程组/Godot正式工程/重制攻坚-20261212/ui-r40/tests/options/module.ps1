param([string]$Root=(Get-Location).Path)
$ErrorActionPreference='Stop'
$work=Join-Path $Root '临时\r40native\options'
$candidate=(Resolve-Path (Join-Path $PSScriptRoot '..\..\project')).Path
$bin=Join-Path $Root '工具\Godot便携\4.7.2-stable\Godot_v4.7.2-stable_win64_console.exe'
$pck=Join-Path $Root '成品\我们没有翅膀 重制版\Wingless.pck'
$data=Join-Path $Root '成品\我们没有翅膀 重制版\formal_data'
$base='41b7e3c45e5ae73dbf40a107d72429b47a6f0e157705a941abbf98257288e569'
if (!(Test-Path -LiteralPath $pck) -or (Get-FileHash -LiteralPath $pck).Hash -ne $base) {
    $pck=Join-Path $Root '临时\翼重制后端-20261216\exec\r10\Wingless.pck'
    if ((Get-FileHash -LiteralPath $pck).Hash -ne $base) {throw 'r10 base mismatch'}
}
$homeRoot=Join-Path $work ('module-'+[DateTime]::Now.ToString('yyyyMMdd-HHmmssfff'))
New-Item -ItemType Directory -Path $homeRoot | Out-Null
$project=@('config_version=5','[application]','config/name="r40-options-module"','[display]','window/size/viewport_width=1280','window/size/viewport_height=960')
$project | Set-Content (Join-Path $homeRoot 'project.godot') -Encoding utf8NoBOM
$original=@{}
try {
    foreach ($name in 'APPDATA','LOCALAPPDATA','USERPROFILE','TEMP','TMP') {
        $original[$name]=[Environment]::GetEnvironmentVariable($name)
        $sub=Join-Path $homeRoot $name
        New-Item -ItemType Directory -Path $sub | Out-Null
        [Environment]::SetEnvironmentVariable($name,$sub)
    }
    & $bin --headless --path $homeRoot --audio-driver Dummy --log-file "$homeRoot\module.log" --script (Join-Path $PSScriptRoot 'module.gd') -- $pck $candidate "--formal-data-root=$data"
    if ($LASTEXITCODE -ne 0 -or (Select-String -Path "$homeRoot\module.log" -Pattern 'ERROR|FAILED|overflow |overlap ')) {throw "Failed $homeRoot"}
    Write-Output $homeRoot
} finally {
    foreach ($name in $original.Keys) {[Environment]::SetEnvironmentVariable($name,$original[$name])}
}
