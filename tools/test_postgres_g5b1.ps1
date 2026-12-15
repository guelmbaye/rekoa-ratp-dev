param([Parameter(Mandatory=$true)][string]$ModelDir)
# Dedicated disposable dev database; loopback only. Does not touch other containers.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
$Name = 'rekoa-g5b1-' + [guid]::NewGuid().ToString('N').Substring(0,12)
$Password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$Image = 'postgres@sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a'
$Expected = 'sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a'
$ExitCode = 1
$Created = $false
$PreviousDsn = $env:REKOA_TEST_POSTGRES_DSN
try {
    $Id = docker image inspect $Image --format '{{.Id}}'
    if ($LASTEXITCODE -ne 0 -or $Id -ne $Expected) { throw 'G0 PostgreSQL image not available or image ID mismatch' }
    $ContainerId = docker run --pull never --detach --rm --name $Name --publish '127.0.0.1::5432' --env "POSTGRES_PASSWORD=$Password" --env 'POSTGRES_USER=rekoa_demo' --env 'POSTGRES_DB=rekoa_demo' $Image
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
    $Started = [DateTimeOffset]::UtcNow
    & .\.venv\Scripts\python.exe tools\verify_gate5b1.py --postgres --model-dir $ModelDir --out evidence/local/gate5b1.json
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -eq 0) {
        try {
            $Report = Get-Content -LiteralPath 'evidence/local/gate5b1.json' -Raw | ConvertFrom-Json
            if ($Report.release -ne '0.6.1' -or $Report.gate -ne '5b1' -or
                $Report.status -ne 'PASS_GATE5B1' -or
                $Report.test_counts.gate5a_sqlite -ne 33 -or
                $Report.test_counts.gate5a_postgres -ne 33 -or
                $Report.test_counts.gate5b1_sqlite -ne 21 -or
                $Report.test_counts.gate5b1_postgres -ne 21 -or
                $Report.browser.sqlite.checks_passed -ne 27 -or
                $Report.browser.postgres.checks_passed -ne 27 -or
                $Report.semantic_model.status -ne 'PASS_REAL_LOCAL_EMBEDDINGS' -or
                $Report.browser.postgres.backend -ne 'postgres-test' -or
                @($Report.errors).Count -ne 0 -or
                [DateTimeOffset]::Parse($Report.timestamp_utc) -lt $Started) {
                throw 'Unexpected, incomplete or stale Gate 5b1 report'
            }
        } catch {
            $ExitCode = 1
            Write-Warning ('Gate 5b1 report validation failed: ' + $_.Exception.Message)
        }
    }
} finally {
    if ($null -eq $PreviousDsn) { Remove-Item Env:REKOA_TEST_POSTGRES_DSN -ErrorAction SilentlyContinue } else { $env:REKOA_TEST_POSTGRES_DSN=$PreviousDsn }
    if ($Created) { docker stop $Name | Out-Null; if ($LASTEXITCODE -ne 0) { $ExitCode=1; Write-Warning "Cleanup failed; inspect only $Name" } }
    Pop-Location
}
exit $ExitCode
