$ErrorActionPreference = 'Stop'
$project = 'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\GameRepository.uproject'
$exe = 'C:\Users\ROGx\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'
$out = 'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\hero-katana-v23-user-playtest'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$log = Join-Path $out 'game.log'
$launchArgs = @(
  ('"' + $project + '"'),
  '/Game/Tutorial.Tutorial',
  '-game',
  '-DisablePython',
  '-windowed',
  '-ResX=1600',
  '-ResY=900',
  '-WinX=32',
  '-WinY=32',
  '-NoSplash',
  '-log',
  '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False',
  '-ModelContextProtocolPort=47831',
  ('-abslog="' + $log + '"')
)
$p = Start-Process -FilePath $exe -ArgumentList ($launchArgs -join ' ') -PassThru
Start-Sleep -Seconds 14
$p.Refresh()
Write-Output ('USER_PLAYTEST_PID=' + $p.Id)
Write-Output ('USER_PLAYTEST_EXITED=' + $p.HasExited)
Write-Output ('USER_PLAYTEST_WINDOW=' + $p.MainWindowTitle)
if (Test-Path $log) {
  Select-String -Path $log -Pattern 'HERO_KATANA_CLEAR_V23|Fatal error|Failed to compile Material|missing usage flag' |
    ForEach-Object { $_.Line.Trim() }
}
