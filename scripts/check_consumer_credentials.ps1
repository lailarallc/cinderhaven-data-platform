# Go-live step 3: does every consumer repo connect as its own login?
# The owner runs this, from the platform repo folder, after create_consumer_logins.ps1, with:
#
#   powershell -ExecutionPolicy Bypass -File scripts\check_consumer_credentials.ps1
#
# It opens a Fly proxy to production on port 15434, runs scripts\check_consumer_credentials.py (reads only:
# one PASS/FAIL line per repo), and always closes the proxy. It asks for nothing and changes nothing.
# No password is printed.

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$port = 15434

foreach ($tool in 'flyctl', 'python') {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "Missing $tool on PATH. Nothing was checked." -ForegroundColor Red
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
    Write-Host "Checking each repo. A repo read from its Fly app can take up to two minutes."
    python scripts\check_consumer_credentials.py
    $code = $LASTEXITCODE
    if ($code -eq 0) { Write-Host "Step 3 is done: every line says PASS." -ForegroundColor Green }
    else { Write-Host "Step 3 is not done. Don't start the rebuild; give the output above to a session." -ForegroundColor Red }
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
