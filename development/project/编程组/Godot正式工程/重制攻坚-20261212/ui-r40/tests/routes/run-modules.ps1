# 从 Galgame 根目录运行。只加载源脚本和 PCK 资源，不启动游戏。
param(
    [ValidateSet("module","integrate","legacy","domains","persistence","prelude")]
    [string[]]$Names = @("module","integrate","legacy","domains","persistence","prelude"),
    [string]$Package = "成品\我们没有翅膀 重制版\Wingless.pck",
    [string]$DataRoot = "成品\我们没有翅膀 重制版\formal_data"
)
$ErrorActionPreference="Stop"
$source=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\project").Path.Replace("\","/")
$engine=(Resolve-Path -LiteralPath "工具\Godot便携\4.7.2-stable\Godot_v4.7.2-stable_win64_console.exe").Path
$pck=(Resolve-Path -LiteralPath $Package).Path.Replace("\","/")
$data=(Resolve-Path -LiteralPath $DataRoot).Path.Replace("\","/")
$stamp=Get-Date -Format "yyyyMMdd-HHmmss-fff"
$root=(New-Item -ItemType Directory -Force -Path "临时\r40native\routes").FullName
$work=(New-Item -ItemType Directory -Path "$root\checks-$stamp").FullName.Replace("\","/")
Copy-Item -LiteralPath "$PSScriptRoot\runner.gd" -Destination "$work/runner.gd"
[IO.File]::WriteAllText("$work/project.godot",'[application]' + [char]10 + 'config/name="R40RouteCheck"')
$paths=Get-ChildItem -LiteralPath $source -File -Recurse | ForEach-Object { $_.FullName.Replace("\","/").Substring($source.Length+1) }
[IO.File]::WriteAllText("$work/files.txt",($paths -join [char]10))
$old=@{}
foreach ($key in "APPDATA","LOCALAPPDATA","USERPROFILE","TMP","TEMP","ROUTE_INIT"){
    $old[$key]=[Environment]::GetEnvironmentVariable($key)
}
try {
    $env:LOCALAPPDATA="$work/local"
    $env:USERPROFILE="$work/profile"
    $env:TMP="$work/tmp"
    $env:TEMP="$work/tmp"
    foreach ($dir in $env:LOCALAPPDATA,$env:USERPROFILE,$env:TMP) {
        [void](New-Item -ItemType Directory -Path $dir)
    }
    foreach ($name in $Names) {
        $env:APPDATA="$root/appdata-$name/$stamp"
        [void](New-Item -ItemType Directory -Path $env:APPDATA -Force)
        $script=(Resolve-Path -LiteralPath "$PSScriptRoot\$name.gd").Path.Replace("\","/")
        $passes=if ($name -eq "domains") {1,0} else {1}
        foreach ($pass in $passes) {
            $env:ROUTE_INIT=[string]$pass
            $log="$work/$name-$pass.log"
            & $engine --headless --audio-driver Dummy --path $work --log-file $log --script res://runner.gd -- $pck $source $script "--formal-data-root=$data"
            if ($LASTEXITCODE -ne 0 -or (Select-String -LiteralPath $log -Pattern "^(SCRIPT ERROR:|ERROR:)")) {throw "模块验证失败 $log"}
        }
    }
    Write-Output $work
} finally {
    foreach ($key in $old.Keys) {[Environment]::SetEnvironmentVariable($key,$old[$key])}
}
