param(
    [switch]$Headless,
    [switch]$Dialogue,
    [switch]$DialogueLog,
    [ValidateSet('voice', 'save', 'load')][string]$SystemPreview
)

$ErrorActionPreference = 'Stop'
$engineDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'Godot编辑器'
$engine = Join-Path $engineDir 'Godot_v4.7.2-stable_win64.exe'
$console = Join-Path $engineDir 'Godot_v4.7.2-stable_win64_console.exe'

& $console --headless --path $PSScriptRoot --import
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($Headless) {
    $smoke = if ($SystemPreview) { 'res://tests/system_integration_smoke.gd' } elseif ($DialogueLog) { 'res://tests/speech_log_smoke.gd' } elseif ($Dialogue) { 'res://tests/dialogue_smoke.gd' } else { 'res://tests/title_smoke.gd' }
    $smokeArgs = @('--headless', '--path', $PSScriptRoot, '--script', $smoke)
    if ($SystemPreview) { $smokeArgs += @('--', ('--preview-system=' + $SystemPreview)) }
    elseif ($DialogueLog) { $smokeArgs += @('--', '--preview-log') }
    & $console @smokeArgs
    exit $LASTEXITCODE
}

$arguments = @('--path', ('"' + $PSScriptRoot + '"'))
if ($Dialogue -or $DialogueLog -or $SystemPreview) { $arguments += 'res://dialogue/dialogue.tscn' }
if ($SystemPreview) { $arguments += @('--', ('--preview-system=' + $SystemPreview)) }
elseif ($DialogueLog) { $arguments += @('--', '--preview-log') }
Start-Process -FilePath $engine -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Normal
