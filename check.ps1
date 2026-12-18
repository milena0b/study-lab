$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
docker compose config -q
if ($LASTEXITCODE) {throw 'Compose config failed'}
docker build -t study:1 .
if ($LASTEXITCODE) {throw 'Image build failed'}
$uid = docker run --rm study:1 id -u
if ($LASTEXITCODE -or $uid -ne '10001') {throw 'Container UID check failed'}
docker run --rm --mount "type=bind,source=$PSScriptRoot/test_app.py,target=/app/test_app.py,readonly" study:1 python -B -m unittest
if ($LASTEXITCODE) {throw 'Tests failed'}
Write-Host 'OK: Compose, UID 10001, API tests'
