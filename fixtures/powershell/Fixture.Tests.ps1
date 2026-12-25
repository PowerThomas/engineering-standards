BeforeAll {
    Import-Module (Join-Path $PSScriptRoot 'Fixture.psm1') -Force
}

Describe 'Get-FixtureValue' {
    It 'returns the expected value' {
        Get-FixtureValue | Should -Be 42
    }
}
