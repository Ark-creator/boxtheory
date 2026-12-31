# Windows PowerShell 5.1. No arguments verify the 40 INIs without starting MT5.
# -Generate writes only the INIs. -Attempt <case> starts one fresh portable tester.
[CmdletBinding(DefaultParameterSetName = 'Check')]
param(
    [Parameter(ParameterSetName = 'Generate', Mandatory = $true)]
    [switch]$Generate,
    [Parameter(ParameterSetName = 'Attempt', Mandatory = $true)]
    [string]$Attempt,
    [Parameter(ParameterSetName = 'Attempt')]
    [ValidateRange(5, 600)]
    [int]$TimeoutSeconds = 60
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$docs = Join-Path $root 'docs\research\m1-lab-mt5-2026-12-26\native'
$expert = 'GoldLogic_M1_Evidence'
$eaDir = Join-Path $root "mt5\$expert"
$cases = @{}

function Assert-OrdinaryPath([string]$Path) {
    # Do not follow junctions or symbolic links into other installations.
    $item = Get-Item -LiteralPath $Path -Force
    while ($null -ne $item) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Refusing a reparse point at $($item.FullName)"
        }
        if ($item -is [IO.DirectoryInfo]) { $item = $item.Parent }
        else { $item = $item.Directory }
    }
}

function New-LocalDirectory([string]$Path) {
    # Validate ancestors before creating the first missing component.
    if (-not [IO.Directory]::Exists($Path)) {
        New-LocalDirectory ([IO.Path]::GetDirectoryName($Path))
        [void][IO.Directory]::CreateDirectory($Path)
    }
    Assert-OrdinaryPath $Path
}

if ($Generate) { New-LocalDirectory $docs }
foreach ($control in 'Trial07', 'Momentum09', 'E06', 'E09', 'L21') {
    foreach ($span in @('04-16', '16-25')) {
        $first, $end = $span.Split('-')
        foreach ($delay in 0, 250, 500, 1000) {
            $id = "$control-202612$first-$end-$($delay)ms"
            $ini = Join-Path $docs "$id.ini"
            $lines = @(
                '[Experts]'
                'Enabled=0'
                'AllowLiveTrading=0'
                'AllowDllImport=0'
                '[Tester]'
                "Expert=$expert\$expert.ex5"
                "ExpertParameters=Round19-$control.set"
                'Symbol=XAUUSD-STDc'
                'Period=M1'
                'Model=4'
                "ExecutionMode=$delay"
                "FromDate=2026.12.$first"
                "ToDate=2026.12.$end"
                'Deposit=1000'
                'Currency=USD'
                'Leverage=1:500'
                'Optimization=0'
                'ForwardMode=0'
                'UseLocal=1'
                'UseRemote=0'
                'UseCloud=0'
                'Visual=0'
                "Report=$id.htm"
                'ReplaceReport=0'
                'ShutdownTerminal=1'
            )
            if ($Generate) {
                if ([IO.File]::Exists($ini)) { Assert-OrdinaryPath $ini }
                [IO.File]::WriteAllLines($ini, [string[]]$lines, [Text.Encoding]::ASCII)
            }
            Assert-OrdinaryPath $ini
            if (([IO.File]::ReadAllLines($ini) -join [char]10) -cne ($lines -join [char]10)) {
                throw "Unexpected tester settings in $ini"
            }
            $cases[$id] = @{ Control = $control; Lines = $lines }
        }
    }
}
if ($PSCmdlet.ParameterSetName -ne 'Attempt') {
    Write-Output "Checked $($cases.Count) native tester configurations. No terminal started."
    return
}
if ($cases.Keys -cnotcontains $Attempt) {
    throw 'Choose an exact INI filename without its extension, for example Trial07-20261204-16-0ms.'
}

# Restrict the launcher to the reviewed 1.10 tester-only build and its five presets.
$hashes = @{
    'GoldLogic_M1_Evidence.ex5' = '9981979610570FF79846FB0A3723D43286862C796E0C81665B0DA171427C1432'
    'Round19-L21.set' = '2ADA6E6719F40DB1B9A975F32A3AAF07F8B355C53974CDF32D1844CFD3B950C8'
    'Round19-E06.set' = '8AAD69F27E84DA39CDBEAFCEC16ED463D17F371774DBCBDE8172639824A82781'
    'Round19-E09.set' = '26FB59E618C7CAB38215478C8575F2773FE31BE013577EBE3EC4B5742138EFDE'
    'Round19-Trial07.set' = 'BE7C5AE481F1B62B3B4A49CA891F0295295FE8ED302948FDB09318A4D80F12D7'
    'Round19-Momentum09.set' = '1D2E554062E8F3EF30102A1385F327DF2FD0D3F33A357466EF5A282A3F416C5B'
}
function Copy-CheckedFile([string]$Source, [string]$Destination, [string]$ExpectedHash) {
    Assert-OrdinaryPath $Source
    $original = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash
    if ($ExpectedHash -and $original -ne $ExpectedHash) { throw "Unexpected file hash for $Source" }
    [IO.File]::Copy($Source, $Destination, $false)
    if ((Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash -ne $original) {
        throw "File verification failed for $Destination"
    }
    return $original
}

$private = Join-Path $root 'storage\app\private\signal-research'
New-LocalDirectory $private
$run = Join-Path $private ('m1-native-' + [guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $run) { throw 'Refusing to reuse a terminal directory.' }
New-LocalDirectory $run
$eaTarget = Join-Path $run "MQL5\Experts\$expert"
$setTarget = Join-Path $run 'MQL5\Profiles\Tester'
New-LocalDirectory $eaTarget
New-LocalDirectory $setTarget

# Read only the two signed executables. Never import a terminal profile, broker
# configuration, account file, user session, existing tester agents or logs.
$installed = 'C:\Program Files\MetaTrader 5'
$files = [ordered]@{}
foreach ($binary in 'terminal64.exe', 'metatester64.exe') {
    $src = Join-Path $installed $binary
    $dst = Join-Path $run $binary
    $files[$binary] = Copy-CheckedFile $src $dst ''
    $signature = Get-AuthenticodeSignature -LiteralPath $dst
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '^CN=MetaQuotes Ltd\.,') {
        throw "Missing or invalid MetaQuotes signature on $binary"
    }
}
$terminal = Join-Path $run 'terminal64.exe'
$build = (Get-Item -LiteralPath $terminal).VersionInfo.ProductVersion
if ((Get-Item -LiteralPath (Join-Path $run 'metatester64.exe')).VersionInfo.ProductVersion -ne $build) {
    throw 'MT5 terminal and local agent versions differ.'
}
$set = 'Round19-' + $cases[$Attempt].Control + '.set'
$files["$expert.ex5"] = Copy-CheckedFile (Join-Path $eaDir "$expert.ex5") (Join-Path $eaTarget "$expert.ex5") $hashes["$expert.ex5"]
$files[$set] = Copy-CheckedFile (Join-Path $eaDir $set) (Join-Path $setTarget $set) $hashes[$set]

# Use only generated settings. The working directory holds this single attempt.
$config = Join-Path $run 'tester.ini'
[IO.File]::WriteAllLines($config, [string[]]$cases[$Attempt].Lines, [Text.Encoding]::ASCII)
$files['tester.ini'] = (Get-FileHash -LiteralPath $config -Algorithm SHA256).Hash
$receipt = [ordered]@{
    case = $Attempt
    build = $build
    sha256 = $files
    startedUtc = [datetime]::UtcNow.ToString('o')
    timeoutSeconds = $TimeoutSeconds
    processId = $null
    exitCode = $null
    state = 'starting'
    reportPresent = $false
    verifiedRealTicks = $false
}
$record = Join-Path $run 'attempt.json'
$receipt | ConvertTo-Json | Set-Content -LiteralPath $record -Encoding UTF8
Write-Output "Private attempt directory $run"
$process = $null
try {
    $process = Start-Process -FilePath $terminal -WorkingDirectory $run -WindowStyle Hidden -PassThru -ArgumentList @('/portable', ('/config:"' + $config + '"'))
    $receipt.processId = $process.Id
    if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
        # Never search processes by name or terminate an existing MT5 session.
        if (-not $process.HasExited) {
            if ($process.MainModule.FileName -ine $terminal) { throw 'Cannot verify isolated process path.' }
            $process.Kill()
            if (-not $process.WaitForExit(5000)) { throw 'The isolated process did not exit.' }
        }
        $receipt.state = 'timeout'
    } else {
        $receipt.state = 'exited'
    }
    $receipt.exitCode = $process.ExitCode
    $receipt.reportPresent = [IO.File]::Exists((Join-Path $run "$Attempt.htm"))
} catch {
    $receipt.state = 'error'
    throw
} finally {
    if ($null -ne $process) { $process.Dispose() }
    $receipt | ConvertTo-Json | Set-Content -LiteralPath $record -Encoding UTF8
}
$receipt | ConvertTo-Json
if ($receipt.state -ne 'exited' -or $receipt.exitCode -ne 0 -or -not $receipt.reportPresent) {
    throw 'No completed native test. See the private attempt receipt.'
}
Write-Warning 'Report found. Verify broker symbol, real-tick coverage, settings and costs before using any result.'
