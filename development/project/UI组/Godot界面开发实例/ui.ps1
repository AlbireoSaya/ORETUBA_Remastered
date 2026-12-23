param([ValidateSet('editor','play','baseline')][string]$Mode = 'editor')
$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot '游戏工程'
$engine = Join-Path $PSScriptRoot 'Godot编辑器/Godot_v4.7.2-stable_win64.exe'
$snapshot = Join-Path $PSScriptRoot 'Windows基线'
$privateData = Join-Path $PSScriptRoot '隔离测试数据'
$env:APPDATA = Join-Path $privateData 'Roaming'
$env:LOCALAPPDATA = Join-Path $privateData 'Local'
[void][IO.Directory]::CreateDirectory($env:APPDATA)
[void][IO.Directory]::CreateDirectory($env:LOCALAPPDATA)
if ($Mode -eq 'baseline') {
    Start-Process -FilePath (Join-Path $snapshot 'Wingless.exe') -WorkingDirectory $snapshot
} else {
    $options = @('--path', ('"' + $project + '"'))
    if ($Mode -eq 'editor') { $options += '--editor' }
    if ($Mode -eq 'play' -and !(Test-Path -LiteralPath (Join-Path $project '.godot/global_script_class_cache.cfg'))) {
        $console = Join-Path $PSScriptRoot 'Godot编辑器/Godot_v4.7.2-stable_win64_console.exe'
        & $console --headless --path $project --import
        if ($LASTEXITCODE -ne 0) { throw '工程导入失败，请查看上面的 Godot 日志。' }
    }
    Start-Process -FilePath $engine -ArgumentList $options -WorkingDirectory $project
}
