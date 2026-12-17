# Local development PostgreSQL without admin rights or Docker.
#   .\db\db.ps1 start | stop | status
# pg_ctl drops administrator privileges itself, so this also works from an elevated shell.
param([ValidateSet('start','stop','status')][string]$Action = 'start',
      [string]$Dir = $(if ($env:MEDFLOW_DEVDB_DIR) { $env:MEDFLOW_DEVDB_DIR } else { Join-Path $env:LOCALAPPDATA 'medflow-devdb' }))
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$bin = Join-Path $Dir 'node_modules\@embedded-postgres\windows-x64\native\bin'
$data = Join-Path $Dir 'data'
if (-not (Test-Path $bin)) {
  New-Item -ItemType Directory -Force $Dir | Out-Null
  Copy-Item (Join-Path $PSScriptRoot 'package.json') $Dir
  Push-Location $Dir; npm install --no-fund --no-audit; Pop-Location
}
if (-not (Test-Path (Join-Path $data 'PG_VERSION'))) {
  $line = Get-Content (Join-Path $root '.env') | Where-Object { $_ -like 'PGSUPERPASSWORD=*' }
  if (-not $line) { throw 'PGSUPERPASSWORD missing from .env' }
  $pw = Join-Path $Dir 'pw.tmp'
  Set-Content -Encoding ascii $pw ($line -split '=', 2)[1]
  & "$bin\initdb.exe" -D $data -U postgres --pwfile=$pw --auth=scram-sha-256 --encoding=UTF8 --locale=C
  Remove-Item $pw
}
switch ($Action) {
  'start'  { & "$bin\pg_ctl.exe" -D $data -l (Join-Path $Dir 'postgres.log') -o '-p 54329 -h 127.0.0.1' -w start }
  'stop'   { & "$bin\pg_ctl.exe" -D $data -m fast stop }
  'status' { & "$bin\pg_ctl.exe" -D $data status }
}
