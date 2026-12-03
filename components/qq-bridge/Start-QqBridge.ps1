[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$BridgeRoot,

    [string]$NodePath,

    [string]$QQPath,

    [string]$FfmpegBin
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

if (-not (Test-Path -LiteralPath $BridgeRoot -PathType Container)) {
    throw 'The LuckyLilliaBot installation directory does not exist.'
}

$bridge = (Resolve-Path -LiteralPath $BridgeRoot).ProviderPath
$entry = Join-Path $bridge 'bin\llbot\llbot.js'
if (-not (Test-Path -LiteralPath $entry -PathType Leaf)) {
    throw 'The installation must contain bin\llbot\llbot.js.'
}

if ($QQPath -and -not (Test-Path -LiteralPath $QQPath -PathType Leaf)) {
    throw 'The specified QQ executable does not exist.'
}

if ($NodePath) {
    if (-not (Test-Path -LiteralPath $NodePath -PathType Leaf)) {
        throw 'The specified Node.js executable does not exist.'
    }
    $node = (Resolve-Path -LiteralPath $NodePath).ProviderPath
} else {
    $node = (Get-Command node -CommandType Application | Select-Object -First 1).Source
}

if ($FfmpegBin) {
    $ffmpeg = Join-Path $FfmpegBin 'ffmpeg.exe'
    if (-not (Test-Path -LiteralPath $ffmpeg -PathType Leaf)) {
        throw 'The FFmpeg directory must contain ffmpeg.exe.'
    }
    $ffmpegDirectory = (Resolve-Path -LiteralPath $FfmpegBin).ProviderPath
}

$silkOutput = Join-Path $bridge 'data\plugin-data\@luckylillia-dev+plugin-nt-protocol\temp'
New-Item -ItemType Directory -Path $silkOutput -Force | Out-Null

$originalPath = $env:PATH
Push-Location -LiteralPath $bridge
try {
    if ($FfmpegBin) {
        $env:PATH = $ffmpegDirectory + [IO.Path]::PathSeparator + $originalPath
    }
    & $node $entry --no-manager
    $nodeExitCode = $LASTEXITCODE
} finally {
    $env:PATH = $originalPath
    Pop-Location
}

exit $nodeExitCode
