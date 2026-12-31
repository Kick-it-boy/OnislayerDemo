$ErrorActionPreference = 'Stop'
$project = 'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\GameRepository.uproject'
$engine = 'C:\Users\ROGx\Epic Games\UE_5.9'
$out = 'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\dojo-refined\boundary'
$cases = @(
    @{ Name = 'North'; Key = 'W' },
    @{ Name = 'South'; Key = 'S' },
    @{ Name = 'West'; Key = 'D' },
    @{ Name = 'East'; Key = 'A' }
)
foreach ($case in $cases) {
    $name = $case.Name
    & "$PSScriptRoot\ue-playtest.ps1" -Project $project -EngineRoot $engine -Map "/Game/QA/KyotoBoundary_$name" -OutDir "$out\$name" -Steps "wait 3; hold $($case.Key) 2; wait 1; shot boundary" -ExtraArgs '-DojoTelemetry' -LogGrep 'TEL '
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
