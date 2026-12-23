[CmdletBinding()]
param(
    [ValidateSet('Play', 'Stage', 'Prepare', 'Headless', 'Reference')]
    [string]$Mode = 'Play',
    [switch]$Baseline,
    [switch]$Candidate,
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}$')]
    [string]$Profile,
    [string]$ScriptPath,
    [string[]]$UserArguments = @()
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1')
$uiRoot = Split-Path -Parent $PSScriptRoot
$workspace = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../../..'))
$r27 = Join-Path $workspace '临时/六源高清素材统一/共同九页产品隔离-r01'
$source = Join-Path $r27 'source-r08/project'
$sourceSeal = Join-Path $r27 'source-r08/signed-combination.json'
$windows = Join-Path $r27 'windows-r03'
$runtimeRoot = Join-Path $PSScriptRoot 'runtime'
$engineDir = Join-Path $uiRoot 'Godot编辑器'
$engine = Join-Path $engineDir 'Godot_v4.7.2-stable_win64.exe'
$console = Join-Path $engineDir 'Godot_v4.7.2-stable_win64_console.exe'
$sourceSealHash = '668ffbe3ec1448c595e88baf5eaa958836bc4137cf6e483a8993cd04ce8e6a19'
$pckHash = '6af3058ad7d7c5a00ae532740aa028abaf9a521acec6b3b9570b394d19412154'

function Get-FileDigest([string]$Path) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "找不到联调文件 $Path"
    }
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Assert-FileDigest([string]$Path, [string]$Expected) {
    if ((Get-FileDigest $Path) -ne $Expected) {
        throw "联调文件的 SHA-256 与封签不匹配 $Path"
    }
}

function New-Folder([string]$Path) {
    [void][IO.Directory]::CreateDirectory($Path)
}

function Set-PrivateEnvironment([string]$StatePath) {
    $folders = @{APPDATA = 'Roaming'; LOCALAPPDATA = 'Local'; TEMP = 'Temp'; TMP = 'Temp'}
    foreach ($key in $folders.Keys) {
        $directory = Join-Path $StatePath $folders[$key]
        New-Folder $directory
        [Environment]::SetEnvironmentVariable($key, $directory, 'Process')
    }
}

function Join-ProcessArguments([string[]]$Values) {
    ($Values | ForEach-Object {
        if ($_ -eq '' -or $_ -match '[\s"]') {
            '"' + ($_ -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
        } else { $_ }
    }) -join ' '
}

function Link-GameData([string]$Mirror) {
    foreach ($name in @('formal_data', 'np-media', 'prelude-source')) {
        $original = Get-Item -LiteralPath (Join-Path $windows $name) -Force
        $originalTarget = if ($original.LinkType -eq 'Junction') { @($original.Target)[0] } else { $original.FullName }
        if (!(Test-Path -LiteralPath $originalTarget -PathType Container)) {
            throw "r27 资源目录失效 $originalTarget"
        }
        $linkPath = Join-Path $Mirror $name
        $current = Get-Item -LiteralPath $linkPath -Force -ErrorAction SilentlyContinue
        if ($null -eq $current) {
            New-Item -ItemType Junction -Path $linkPath -Target $originalTarget | Out-Null
        } elseif ($current.LinkType -ne 'Junction' -or @($current.Target)[0] -ne $originalTarget) {
            throw "联调资源联接与 r27 不匹配 $linkPath"
        }
    }
}

function Get-VisualFiles {
    $visual = Join-Path $PSScriptRoot 'visual_patch'
    $prototype = Join-Path $uiRoot '标题界面试玩'
    $canvasRoot = Join-Path $prototype 'flowchart'
    $files = @{
        'formal/navigation.gd' = Join-Path $visual 'formal/navigation.gd'
        'formal/player.gd' = Join-Path $visual 'formal/player.gd'
        'formal/flow_choice_proof.gd' = Join-Path $visual 'formal/flow_choice_proof.gd'
        'flowchart/flow_canvas.gd' = Join-Path $canvasRoot 'flow_canvas.gd'
        'flowchart/flow_screen.gd' = Join-Path $canvasRoot 'flow_screen.gd'
        'flowchart/flow_data.gd' = Join-Path $canvasRoot 'flow_data.gd'
        'system/system_button.gd' = Join-Path $prototype 'system/system_button.gd'
        'flowchart/art/sounds/hover_soft.wav' = Join-Path $prototype 'assets/hover_soft.wav'
        'flowchart/art/sounds/down.wav' = Join-Path $prototype 'assets/down.wav'
    }
    foreach ($subfolder in @('nodes', 'routes')) {
        $dir = Join-Path $canvasRoot "art/$subfolder"
        if (!(Test-Path -LiteralPath $dir -PathType Container)) {
            throw "流程图界面素材未交付 $dir"
        }
        $resources = @(Get-ChildItem -LiteralPath $dir -File -Recurse | Where-Object {
            $_.Extension -in @('.png', '.tres') -or ($subfolder -eq 'routes' -and $_.Name.EndsWith('.png.import'))
        })
        if ($resources.Count -eq 0) {
            throw "流程图界面素材目录为空 $dir"
        }
        foreach ($resource in $resources) {
            $leaf = $resource.FullName.Substring($dir.Length + 1).Replace('\', '/')
            $files["flowchart/art/$subfolder/$leaf"] = $resource.FullName
        }
    }
    $files
}

function Copy-GameFile([string]$InputPath, [string]$OutputPath, [string]$Expected) {
    if (Test-Path -LiteralPath $OutputPath -PathType Leaf) {
        Assert-FileDigest $OutputPath $Expected
        return
    }
    New-Folder (Split-Path -Parent $OutputPath)
    [IO.File]::Copy($InputPath, $OutputPath)
    Assert-FileDigest $OutputPath $Expected
}

function Import-GameProject([string]$Project, [string]$Mirror) {
    Set-PrivateEnvironment (Join-Path $Mirror 'import-state')
    $log = Join-Path $Mirror 'import.log'
    $stdout = Join-Path $Mirror 'import.stdout.log'
    $stderr = Join-Path $Mirror 'import.stderr.log'
    $args = Join-ProcessArguments @('--headless', '--path', $Project, '--log-file', $log, '--import')
    $import = Start-Process -FilePath $console -ArgumentList $args -WorkingDirectory $Project -PassThru -Wait -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $errors = Select-String -LiteralPath @($log, $stdout, $stderr) -CaseSensitive -Pattern '(SCRIPT ERROR|Parse Error|ERROR:)'
    if ($import.ExitCode -ne 0 -or $errors -or !(Test-Path -LiteralPath (Join-Path $Project '.godot/global_script_class_cache.cfg'))) {
        throw "Godot 工程导入失败，请查阅 $log 和 $stderr"
    }
}

function Prepare-GameMirror {
    Assert-FileDigest $sourceSeal $sourceSealHash
    $seal = Get-Content -Encoding UTF8 -Raw -LiteralPath $sourceSeal | ConvertFrom-Json
    $release = $null
    $frozen = $null
    if (!$Baseline -and !$Candidate) {
        $releasePath = Join-Path $PSScriptRoot 'release-r02.json'
        $release = Get-Content -Encoding UTF8 -Raw -LiteralPath $releasePath | ConvertFrom-Json
        if ($release.schema -ne 'wingless-flow-ui-release/1' -or $release.runtime_sha256 -notmatch '^[a-f0-9]{64}$') {
            throw "流程图交付封签无效 $releasePath"
        }
        $frozenRoot = Join-Path $runtimeRoot "r27-$($release.runtime_sha256.Substring(0, 16))"
        $frozenReceipt = Join-Path $frozenRoot 'prepared.json'
        if (Test-Path -LiteralPath $frozenReceipt -PathType Leaf) {
            Assert-FileDigest $frozenReceipt $release.prepared_receipt_sha256
            $frozen = Get-Content -Encoding UTF8 -Raw -LiteralPath $frozenReceipt | ConvertFrom-Json
        }
    }
    $files = [ordered]@{}
    foreach ($item in $seal.source_files.PSObject.Properties) {
        $path = Join-Path $source $item.Name
        Assert-FileDigest $path $item.Value
        $files[$item.Name] = [ordered]@{ path = $path; sha256 = $item.Value }
    }
    $visual = [ordered]@{}
    if ($null -ne $frozen) {
        foreach ($item in $frozen.pins.visual_files.PSObject.Properties) {
            $visual[$item.Name] = $item.Value
            $files[$item.Name] = [ordered]@{ path = Join-Path $frozenRoot "project/$($item.Name)"; sha256 = $item.Value }
        }
    } elseif (!$Baseline) {
        $overlays = Get-VisualFiles
        foreach ($relative in ($overlays.Keys | Sort-Object)) {
            $hash = Get-FileDigest $overlays[$relative]
            $visual[$relative] = $hash
            $files[$relative] = [ordered]@{ path = $overlays[$relative]; sha256 = $hash }
        }
    }
    $pins = [ordered]@{ source = $sourceSealHash; reference_pck = $pckHash; visual_files = $visual }
    $hashProvider = [Security.Cryptography.SHA256]::Create()
    try {
        $version = [BitConverter]::ToString($hashProvider.ComputeHash([Text.Encoding]::UTF8.GetBytes(
            (ConvertTo-Json -InputObject $pins -Depth 4 -Compress)
        ))).Replace('-', '').ToLowerInvariant()
    } finally { $hashProvider.Dispose() }
    $mirror = Join-Path $runtimeRoot "r27-$($version.Substring(0, 16))"
    if ($null -ne $release -and $release.runtime_sha256 -ne $version) {
        throw "界面组件与流程图交付版的指纹不一致 $releasePath"
    }
    $project = Join-Path $mirror 'project'
    $receipt = Join-Path $mirror 'prepared.json'
    $mutex = New-Object Threading.Mutex($false, "Local\WinglessFlowUI-$version")
    try {
        if (!$mutex.WaitOne([TimeSpan]::FromSeconds(60))) {
            throw "正在导入同一联调工程 $project"
        }
        try {
            New-Folder $mirror
            Link-GameData $mirror
            $ready = Test-Path -LiteralPath $receipt -PathType Leaf
            foreach ($relative in $files.Keys) {
                $item = $files[$relative]
                $dest = Join-Path $project $relative
                if ($ready) {
                    Assert-FileDigest $dest $item.sha256
                } else {
                    Copy-GameFile $item.path $dest $item.sha256
                }
            }
            if ($Mode -ne 'Stage' -and (!$ready -or !(Test-Path -LiteralPath (Join-Path $project '.godot/global_script_class_cache.cfg')))) {
                Import-GameProject $project $mirror
            }
            if (!$ready -and $Mode -ne 'Stage') {
                $data = [ordered]@{
                    version = $version
                    project = $project
                    reference_package = $windows
                    pins = $pins
                }
                [IO.File]::WriteAllText($receipt, (ConvertTo-Json -InputObject $data -Depth 6), [Text.UTF8Encoding]::new($false))
            }
        } finally { $mutex.ReleaseMutex() }
    } finally { $mutex.Dispose() }
    $project
}

if ($ScriptPath -and $Mode -ne 'Headless') { throw 'ScriptPath 只用于 Headless 模式。' }
if ($UserArguments.Count -and $Mode -ne 'Headless') { throw 'UserArguments 只用于 Headless 模式。' }
Assert-FileDigest (Join-Path $windows 'Wingless.pck') $pckHash
Assert-FileDigest (Join-Path $windows 'formal_data/流程图/chapter-directory-r01.json') 'e242a19207434d7c1301edac433d6e765d7dffb6824b372c6a4763aece8942f3'
Assert-FileDigest (Join-Path $windows 'formal_data/执行稿/r07/manifest.json') '7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69'
foreach ($relative in @('np-media/index.json', 'prelude-source')) {
    if (!(Test-Path -LiteralPath (Join-Path $windows $relative))) {
        throw "找不到 r27 运行资源 $relative"
    }
}

$oldEnvironment = @{}
foreach ($key in @('APPDATA', 'LOCALAPPDATA', 'TEMP', 'TMP')) {
    $oldEnvironment[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
}
try {
    if (!$Profile) {
        $Profile = switch ($Mode) {
            'Headless' { 'headless' }
            'Reference' { 'reference' }
            default { if ($Candidate) { 'candidate-player' } else { 'player' } }
        }
    }
    $profilePath = Join-Path (Join-Path $PSScriptRoot 'profiles') $Profile
    $sessionLog = Join-Path $profilePath ('game-' + [DateTime]::Now.ToString('yyyyMMdd-HHmmss-fff') + '.log')
    if ($Mode -eq 'Reference') {
        $reference = Join-Path $windows 'Wingless.exe'
        Assert-FileDigest $reference 'd34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562'
        Set-PrivateEnvironment $profilePath
        $args = Join-ProcessArguments @('--log-file', $sessionLog)
        Start-Process -FilePath $reference -ArgumentList $args -WorkingDirectory $windows -WindowStyle Normal
    } else {
        $project = Prepare-GameMirror
        if ($Mode -in @('Stage', 'Prepare')) { Write-Output $project; return }
        Set-PrivateEnvironment $profilePath
        $arguments = @('--path', $project, '--log-file', $sessionLog)
        if ($Mode -eq 'Headless') {
            $arguments += '--headless'
            if ($ScriptPath) { $arguments += @('--script', $ScriptPath) }
            else { $arguments += @('--quit-after', '120') }
            if ($UserArguments.Count) { $arguments += @('--') + $UserArguments }
            & $console @arguments
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } else {
            Start-Process -FilePath $engine -ArgumentList (Join-ProcessArguments $arguments) -WorkingDirectory $project -WindowStyle Normal
        }
    }
} finally {
    foreach ($key in $oldEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($key, $oldEnvironment[$key], 'Process')
    }
}
