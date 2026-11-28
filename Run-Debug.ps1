$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONIOENCODING = 'utf-8'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$connected = $false
$probe = [System.Net.Sockets.TcpClient]::new()
try { $probe.Connect('127.0.0.1',8768); $connected = $true } catch {} finally { $probe.Dispose() }
if (-not $connected) {
    & $python -B scripts/start_local_model.py --model 3b
    if ($LASTEXITCODE -ne 0) { throw 'Local model could not start. See the error above.' }
}
$runName = 'runs/unified_debug_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
& $python -B scripts/run_experiment.py --extraction runs/native_upstream_3b/extraction.json --output $runName --question 'Did combined diet and exercise improve office SBP or daytime ambulatory SBP compared with advice only?' --allow-unreviewed --neighbour-mode hops --neighbour-limit 2
if ($LASTEXITCODE -ne 0) { throw "Run failed. Inspect $runName/status.json" }
Write-Host "Saved answer: $PSScriptRoot/$runName/answer.txt"
