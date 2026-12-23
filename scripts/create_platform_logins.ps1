# Plan U12, step 1: the platform's own logins (deploy-costing.yml's two, and one reader for each canon script).
# The owner runs this, from the platform repo folder, after create_consumer_logins.ps1, with:
#
#   powershell -ExecutionPolicy Bypass -File scripts\create_platform_logins.ps1
#
# and, after the rebuild and its checks, to drop the rebuild's login:
#
#   powershell -ExecutionPolicy Bypass -File scripts\create_platform_logins.ps1 -Retire
#
# It opens a Fly proxy to production on port 15434, runs scripts\create_platform_logins.py (survey, backup read
# back, the plan, a typed word, one transaction, PASS/FAIL per login), and always closes the proxy.
# No password is printed. A login that already exists is skipped: this script never rotates.
param([switch]$Retire)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$port = 15434

foreach ($tool in 'flyctl', 'gh', 'git', 'python') {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Missing $tool on PATH. Nothing changed." -ForegroundColor Red
        exit 1
    }
}

Write-Host "Opening the Fly proxy to cinderhaven-db on port $port ..."
$proxy = Start-Process flyctl -ArgumentList "proxy $($port):5432 -a cinderhaven-db" -PassThru -WindowStyle Hidden
$code = 1
try {
    $open = $false
    for ($i = 0; $i -lt 30 -and -not $open; $i++) {
        Start-Sleep -Seconds 1
        try { $c = New-Object Net.Sockets.TcpClient('127.0.0.1', $port); $c.Close(); $open = $true } catch { }
    }
    if (-not $open) { throw "The Fly proxy did not open on port $port. Is flyctl logged in (flyctl auth whoami)?" }

    # Production through a fly tunnel: the guard refuses it unless this is set, for this run only.
    $env:ALLOW_PROD_DB = '1'
    $env:MOVE_PROXY_PORT = "$port"
    $pyArgs = @('scripts\create_platform_logins.py')
    if ($Retire) { $pyArgs += '--retire' }
    python @pyArgs
    $code = $LASTEXITCODE
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
}
finally {
    Remove-Item Env:ALLOW_PROD_DB -ErrorAction SilentlyContinue
    Remove-Item Env:MOVE_PROXY_PORT -ErrorAction SilentlyContinue
    if ($proxy -and -not $proxy.HasExited) { Stop-Process -Id $proxy.Id -Force }
    Write-Host "Fly proxy closed."
}
exit $code
