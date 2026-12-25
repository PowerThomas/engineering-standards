$ErrorActionPreference = 'Stop'
# This toy module declares no external dependencies. Fail if that changes.
$source = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Fixture.psm1') -Raw
if ($source -match '(?im)^\s*#requires\s+-modules|\bImport-Module\b|\busing\s+module\b') {
    throw 'Fixture now requires an explicit dependency inventory and advisory check.'
}
Write-Output 'Fixture has no declared external runtime modules.'
