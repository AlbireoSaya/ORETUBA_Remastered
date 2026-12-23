param(
    [Parameter(Mandatory)][string]$Project,
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]+$')][string]$Attempt,
    [Parameter(Mandatory)][string]$Script,
    [string]$SeedSave,
    [string[]]$Arguments = @()
)

$ErrorActionPreference = 'Stop'
$caseDir = Join-Path $PSScriptRoot $Attempt
if (Test-Path -LiteralPath $caseDir) { throw "Attempt already exists: $caseDir" }
$folders = @{APPDATA = 'Roaming'; LOCALAPPDATA = 'Local'; TEMP = 'Temp'; TMP = 'Temp'}
foreach ($key in $folders.Keys) {
    $directory = Join-Path $caseDir $folders[$key]
    [void][IO.Directory]::CreateDirectory($directory)
    [Environment]::SetEnvironmentVariable($key, $directory, 'Process')
}
$env:FLOW_QA_PRIVATE_APPDATA = $env:APPDATA
$saves = Join-Path $env:APPDATA 'Wingless/Formal-r07/formal-saves'
[void][IO.Directory]::CreateDirectory($saves)
if ($SeedSave) {
    if (!(Test-Path -LiteralPath $SeedSave -PathType Leaf)) { throw 'Missing frozen seed input' }
    $destination = Join-Path $saves (Split-Path -Leaf $SeedSave)
    [IO.File]::Copy($SeedSave, $destination, $false)
    Get-FileHash -LiteralPath $SeedSave, $destination |
        Format-List | Out-File -LiteralPath (Join-Path $caseDir 'input-digest.txt')
}
$uiRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$engine = Join-Path $uiRoot 'Godot编辑器/Godot_v4.7.2-stable_win64_console.exe'
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$scriptPath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot $Script)).Path
$configuration = @('--headless', '--path', $projectPath, '--script', $scriptPath, '--')
$projectPath | Out-File -LiteralPath (Join-Path $caseDir 'prepared-project.txt')
& $engine @configuration @Arguments 2>&1 | Tee-Object -FilePath (Join-Path $caseDir 'headless.log')
exit $LASTEXITCODE
