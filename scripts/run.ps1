# Start MCP Test Server on 127.0.0.1. Creates .venv on first run. Arguments are passed on:
#   scripts\run.ps1                 serve on the default port (8711)
#   scripts\run.ps1 --port 9000     serve on another port
#   scripts\run.ps1 smoke           run the MCP smoke test against a running server
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$exe = ".venv\Scripts\mcp-test-server.exe"
if (-not (Test-Path $exe)) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Python 3.12 not found (py -3.12)." }
    .venv\Scripts\pip install --quiet --require-hashes -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "pip install failed." }
    .venv\Scripts\pip install --quiet --no-deps -e .
    if ($LASTEXITCODE -ne 0) { throw "pip install failed." }
}
& $exe @args
exit $LASTEXITCODE
