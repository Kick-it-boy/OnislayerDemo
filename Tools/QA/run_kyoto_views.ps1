$ErrorActionPreference = 'Stop'
$project = 'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\GameRepository.uproject'
$engine = 'C:\Users\ROGx\Epic Games\UE_5.9'
$out = 'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\dojo-refined\kyoto-views'
$extra = '-DojoTelemetry -ExecCmds="stat fps,stat unit"'
foreach ($direction in @('North', 'East', 'South', 'West')) {
    & "$PSScriptRoot\ue-playtest.ps1" -Project $project -EngineRoot $engine -Map "/Game/QA/KyotoView_$direction" -OutDir "$out\$($direction.ToLower())" -Steps 'wait 3; shot view; wait 2; shot perf' -ExtraArgs $extra -LogGrep 'TEL '
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
