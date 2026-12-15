param([string]$Image = "pgvector/pgvector:pg16", [string]$Python = ".\.venv\Scripts\python.exe")
# Dedicated disposable dev database; loopback only. Does not touch other containers.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
$Name = 'rekoa-g5e4-' + [guid]::NewGuid().ToString('N').Substring(0,12)
$Password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$ExitCode = 1
$Created = $false
$PreviousDsn = $env:REKOA_TEST_POSTGRES_DSN
try {
    $Id = docker image inspect $Image --format '{{.Id}}'
    if ($LASTEXITCODE -ne 0 -or $Id -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Pull or load pgvector image first' }
    $Expected = $Id
    $ContainerId = docker run --pull never --detach --rm --name $Name --publish '127.0.0.1::5432' --env "POSTGRES_PASSWORD=$Password" --env 'POSTGRES_USER=rekoa_demo' --env 'POSTGRES_DB=rekoa_demo' $Id
    if ($LASTEXITCODE -ne 0) { throw 'Docker startup failed' }
    $Created = $true
    $RunningImage = docker inspect $Name --format '{{.Image}}'
    if ($LASTEXITCODE -ne 0 -or $RunningImage -ne $Expected) { throw 'Running image mismatch' }
    $Ready = $false
    for ($i=0; $i -lt 60; $i++) {
        docker exec $Name pg_isready -U rekoa_demo -d rekoa_demo -h 127.0.0.1 | Out-Null
        if ($LASTEXITCODE -eq 0) { $Ready=$true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $Ready) { throw 'PostgreSQL not ready' }
    $Binding = docker port $Name 5432/tcp
    if ($LASTEXITCODE -ne 0) { throw 'Docker port lookup failed' }
    $Match = [regex]::Match(($Binding -join "`n"), '^127\.0\.0\.1:(\d+)$')
    if (-not $Match.Success) { throw 'Unexpected PostgreSQL port binding' }
    $Port = $Match.Groups[1].Value
    $env:REKOA_TEST_POSTGRES_DSN = "postgresql://rekoa_demo:${Password}@127.0.0.1:${Port}/rekoa_demo"
    docker exec $Name psql -U rekoa_demo -d rekoa_demo -v ON_ERROR_STOP=1 -c 'CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;'
    if ($LASTEXITCODE -ne 0) { throw 'pgvector extension unavailable' }
    $Started = [DateTimeOffset]::UtcNow
    & $Python tools\verify_gate5e4.py --postgres --image-id $Id --out evidence/local/gate5e4.json
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -eq 0) {
        try {
            $Report = Get-Content -LiteralPath 'evidence/local/gate5e4.json' -Raw | ConvertFrom-Json
            if ($Report.release -ne '0.6.8' -or $Report.gate -ne '5e4' -or
                $Report.status -ne 'PASS_GATE5E4' -or $Report.operator_image_id -ne $Id -or
                $Report.test_counts.gate5e3_sqlite -ne 38 -or $Report.test_counts.gate5e3_postgres -ne 38 -or
                $Report.http.sqlite.status -ne 'PASS_HTTP_G5E3' -or $Report.http.postgres.status -ne 'PASS_HTTP_G5E3' -or
                $Report.http.sqlite.checks_passed -ne 11 -or $Report.http.postgres.checks_passed -ne 11 -or
                $Report.asgi.sqlite.status -ne 'PASS_ASGI_G5E4' -or $Report.asgi.postgres.status -ne 'PASS_ASGI_G5E4' -or
                $Report.asgi.sqlite.checks_passed -ne 8 -or $Report.asgi.postgres.checks_passed -ne 8 -or
                $Report.browser.sqlite.status -ne 'PASS_BROWSER_G5E4' -or $Report.browser.postgres.status -ne 'PASS_BROWSER_G5E4' -or
                $Report.browser.sqlite.checks_passed -ne 13 -or $Report.browser.postgres.checks_passed -ne 13 -or
                @($Report.errors).Count -ne 0 -or [DateTimeOffset]::Parse($Report.timestamp_utc) -lt $Started) {
                throw 'Unexpected, incomplete or stale Gate 5e4 report'
            }
        } catch { $ExitCode = 1; Write-Warning ('Gate 5e4 report validation failed: ' + $_.Exception.Message) }
    }
} finally {
    if ($null -eq $PreviousDsn) { Remove-Item Env:REKOA_TEST_POSTGRES_DSN -ErrorAction SilentlyContinue } else { $env:REKOA_TEST_POSTGRES_DSN=$PreviousDsn }
    if ($Created) { docker stop $Name | Out-Null; if ($LASTEXITCODE -ne 0) { $ExitCode=1; Write-Warning "Cleanup failed; inspect only $Name" } }
    Pop-Location
}
exit $ExitCode
