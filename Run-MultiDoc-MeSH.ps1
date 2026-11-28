$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONIOENCODING='utf-8'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$probe=[System.Net.Sockets.TcpClient]::new()
$ready=$false
try{$probe.Connect('127.0.0.1',8768);$ready=$true}catch{}finally{$probe.Dispose()}
if(-not $ready){& $python -B scripts/start_local_model.py --model 3b;if($LASTEXITCODE -ne 0){throw 'Local model failed to start.'}}
if(-not(Test-Path -LiteralPath 'data/multidoc_mesh/mesh_terms.json')){
 & $python -B scripts/fetch_multidoc_mesh.py
 if($LASTEXITCODE -ne 0){throw 'Source download failed.'}
}
& $python -B scripts/run_multidoc_mesh.py
$runCode=$LASTEXITCODE
if(Test-Path -LiteralPath 'runs/multidoc_mesh/view_graph.json'){
 & $python -B scripts/render_multidoc_graph.py
}
if($runCode -ne 0){throw 'Run stopped; stage graph and errors are retained in runs/multidoc_mesh.'}
Write-Host "Graph: $PSScriptRoot/runs/multidoc_mesh/三层知识图谱.html"
Write-Host "Answer: $PSScriptRoot/runs/multidoc_mesh/answer.txt"
