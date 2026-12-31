# ue-editor.ps1 - start / check / stop an Unreal Editor that YOU (the agent) launched, with its MCP server listening.
# ASCII only (Windows PowerShell 5.1).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File ue-editor.ps1 start  -Project <X.uproject> [-Map /Game/Maps/Main] [-Port 8000] [-WaitSec 600]
#   powershell -NoProfile -ExecutionPolicy Bypass -File ue-editor.ps1 status [-Port 8000]
#   powershell -NoProfile -ExecutionPolicy Bypass -File ue-editor.ps1 stop   -EditorPid <pid>
#
# start: refuses if another editor already owns the port (that may be the user's own editor - talk to it or pick -Port),
#   enables the MCP plugins check (ModelContextProtocol + AllToolsets or individual toolset plugins must be in the .uproject), removes a stale autosave
#   restore record (otherwise a modal "Restore Packages" dialog appears at start and MCP never answers), launches the editor
#   with the MCP server forced on, then waits until the server completes an MCP handshake (ue-mcp.py wait).
# -Placement offscreen (default): a normal-size window moved beside the visible desktop - it does not cover the user's work
#   and its viewport still renders (EditorAppToolset.CaptureViewport fails with "Viewport has zero size" on a minimized
#   editor). minimized: the window starts minimized (CaptureViewport then fails). visible (or -Visible): a normal window on screen.
#   Prints EDITOR_PID=<pid> and READY / NOT READY.
# -Culture en (default) runs this editor in English only for this process (the user's language setting is untouched):
#   localized editors return localized Blueprint node type ids (e.g. Chinese categories) that break the graph DSL's event form.
# stop: kills only that pid (and its child processes). Save first (AssetTools.save_assets) - a force stop discards unsaved work.
# C++ projects must be built first (unreal-game-from-scratch: ue-build.ps1 -Target Editor), otherwise the editor shows a
# modal "missing modules - rebuild?" dialog that nobody can answer.
param(
  [Parameter(Position = 0)][ValidateSet('start', 'status', 'stop')][string]$Action = 'status',
  [string]$Project = '',
  [string]$Map = '',
  [int]$Port = 8000,
  [int]$WaitSec = 600,
  [int]$EditorPid = 0,
  [string]$EngineRoot = '',
  [string]$ToolsRoot = '',   # default: %LOCALAPPDATA%\UnrealToolchain
  [string]$Culture = 'en',   # '' = keep the user's editor language. English keeps tool docs, node type ids and the graph DSL consistent
  [switch]$Visible,           # same as -Placement visible
  [ValidateSet('offscreen', 'minimized', 'visible')][string]$Placement = 'offscreen'
)
$ErrorActionPreference = 'Stop'
# env-repair: some agent shells start PowerShell without ProgramFiles/ProgramData/... - restore them from the OS
foreach ($kv in @(@('ProgramFiles','ProgramFiles'), @('ProgramFiles(x86)','ProgramFilesX86'), @('ProgramData','CommonApplicationData'),
                  @('LOCALAPPDATA','LocalApplicationData'), @('APPDATA','ApplicationData'), @('windir','Windows'), @('SystemRoot','Windows'),
                  @('USERPROFILE','UserProfile'))) {
  if (-not [Environment]::GetEnvironmentVariable($kv[0])) { $v = [Environment]::GetFolderPath($kv[1]); if ($v) { [Environment]::SetEnvironmentVariable($kv[0], $v) } }
}
if (-not $ToolsRoot) { $ToolsRoot = Join-Path $env:LOCALAPPDATA 'UnrealToolchain' }
if ($PSVersionTable.PSEdition -eq 'Desktop') { $env:PSModulePath = (Join-Path $env:windir 'System32\WindowsPowerShell\v1.0\Modules') }
function Info([string]$m) { Write-Output ('[ue-editor] ' + $m) }
# Git Bash (and the bash bundled with agent apps) rewrites an argument that starts with '/' into a path under its install:
# /Game/Maps/Main -> C:/.../git/Game/Maps/Main. The engine then silently opens the default map. Undo it.
function Repair-UPath([string]$p) {
  if ($p -and $p -match '^[A-Za-z]:/(?:[^/]+/)*?[Gg]it/(?:usr/)?(?<rest>[A-Za-z0-9_]+/.+)$' -and -not (Test-Path -LiteralPath $p)) {
    $r = '/' + $Matches['rest']; Write-Host ('note: "' + $p + '" was rewritten by the shell; using ' + $r); return $r
  }
  return $p
}
$Map = Repair-UPath $Map
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$mcpPy = Join-Path $here 'ue-mcp.py'

function Port-Owner([int]$p) {
  $c = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $c) { return $null }
  $proc = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
  $cmd = ''
  try { $cmd = (Get-CimInstance Win32_Process -Filter ('ProcessId=' + $c.OwningProcess) -OperationTimeoutSec 5).CommandLine } catch {}
  return New-Object psobject -Property @{ Pid = $c.OwningProcess; Name = $(if ($proc) { $proc.ProcessName } else { '?' }); Cmd = $cmd }
}

function Find-Python {
  foreach ($n in 'python', 'python3') {
    $c = Get-Command $n -ErrorAction SilentlyContinue
    if ($c) { $v = (& $c.Source --version 2>&1 | Select-Object -First 1); if ("$v" -match '^Python 3\.') { return $c.Source } }
  }
  if ($EngineRoot) { $ep = Join-Path $EngineRoot 'Engine\Binaries\ThirdParty\Python3\Win64\python.exe'; if (Test-Path $ep) { return $ep } }
  return ''
}

if ($Action -eq 'status') {
  $o = Port-Owner $Port
  if ($o) { Info ('port ' + $Port + ' owned by ' + $o.Name + ' pid ' + $o.Pid); Write-Output ('CMD: ' + $o.Cmd) } else { Info ('nothing listens on ' + $Port) }
  @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'UnrealEditor*' }) | ForEach-Object { Info ('editor process pid ' + $_.Id + ' title "' + $_.MainWindowTitle + '"') }
  exit 0
}

if ($Action -eq 'stop') {
  if (-not $EditorPid) { throw 'stop needs -EditorPid (only stop an editor you started)' }
  $p = Get-Process -Id $EditorPid -ErrorAction SilentlyContinue
  if (-not $p) { Info 'already gone'; exit 0 }
  if ($p.ProcessName -notlike 'UnrealEditor*') { throw ('pid ' + $EditorPid + ' is ' + $p.ProcessName + ', not an Unreal Editor - refusing') }
  & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /T /F /PID $EditorPid 2>&1 | Out-Null
  # taskkill returns before a large editor process is really gone; until then it may still answer on its port
  try { Wait-Process -Id $EditorPid -Timeout 90 -ErrorAction Stop } catch {}
  $t0 = Get-Date
  while (((Get-Date) - $t0).TotalSeconds -lt 30) {
    $o = Port-Owner $Port
    if (-not $o -or $o.Pid -ne $EditorPid) { break }
    Start-Sleep -Milliseconds 500
  }
  if (Get-Process -Id $EditorPid -ErrorAction SilentlyContinue) { Info ('WARNING: pid ' + $EditorPid + ' still exists after 90s') } else { Info ('stopped ' + $EditorPid) }
  exit 0
}

# ---- start
if (-not $Project) { throw 'start needs -Project' }
$Project = (Resolve-Path $Project).Path
$uproj = Get-Content $Project -Raw | ConvertFrom-Json
$names = @($uproj.Plugins | Where-Object { $_.Enabled } | ForEach-Object { $_.Name })
if ($names -notcontains 'ModelContextProtocol') { Info 'WARNING: plugin ModelContextProtocol is not enabled in the .uproject - no MCP server (see references/setup.md)' }
# tools come from AllToolsets or from individual toolset plugins (ue-new-project.ps1 lists those)
if (-not @($names | Where-Object { $_ -like '*Toolset*' }).Count) {
  Info 'WARNING: no toolset plugin (AllToolsets or *Toolset) is enabled in the .uproject - the MCP server will expose no tools (see references/setup.md)'
}
if (-not $EngineRoot) {
  $assoc = "$($uproj.EngineAssociation)"
  $cands = @((Join-Path $env:ProgramFiles ('Epic Games\UE_' + $assoc)))
  $dat = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
  if (Test-Path $dat) { try { $cands += (Get-Content $dat -Raw | ConvertFrom-Json).InstallationList | ForEach-Object { $_.InstallLocation } } catch {} }
  foreach ($c in $cands) { if ($c -and (Test-Path (Join-Path $c 'Engine\Binaries\Win64\UnrealEditor.exe'))) { $EngineRoot = $c; break } }
}
if (-not $EngineRoot) { throw 'engine not found; pass -EngineRoot' }

$owner = Port-Owner $Port
if ($owner) {
  if ($owner.Cmd -and $owner.Cmd -like ('*' + [IO.Path]::GetFileName($Project) + '*')) {
    Info ('this project is already open in pid ' + $owner.Pid + ' and serving MCP on ' + $Port + ' - reuse it')
    Write-Output ('EDITOR_PID=' + $owner.Pid)
    Write-Output 'READY (already running)'
    exit 0
  }
  Info ('port ' + $Port + ' is owned by ' + $owner.Name + ' pid ' + $owner.Pid + ': ' + $owner.Cmd)
  Write-Output 'NOT STARTED: another process (possibly the user''s own editor) serves this port. Use it, ask, or pass -Port <free port>.'
  exit 4
}

$restore = Join-Path (Split-Path $Project) 'Saved\Autosaves\PackageRestoreData.json'
if (Test-Path $restore) { Remove-Item $restore -Force; Info 'removed stale autosave restore record (it would open a modal dialog and block MCP)' }

$auto = Join-Path $ToolsRoot 'AutoSDK'
if (-not $env:UE_SDKS_ROOT -and (Test-Path (Join-Path $auto 'HostWin64'))) { $env:UE_SDKS_ROOT = $auto }

$sec = '[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]'
$a = @('"' + $Project + '"')
if ($Map) { $a += $Map }
if ($Culture) { $a += ('-culture=' + $Culture) }
$a += @('-nosplash', '-ModelContextProtocolStartServer',
  ('"-ini:EditorPerProjectUserSettings:' + $sec + ':bAutoStartServer=True"'),
  ('"-ini:EditorPerProjectUserSettings:' + $sec + ':ServerPortNumber=' + $Port + '"'),
  ('-ModelContextProtocolPort=' + $Port))
$exe = Join-Path $EngineRoot 'Engine\Binaries\Win64\UnrealEditor.exe'
if ($Visible) { $Placement = 'visible' }
$style = if ($Placement -eq 'minimized') { 'Minimized' } else { 'Normal' }
Add-Type -Namespace UeEd -Name W -MemberDefinition '[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h); [DllImport("user32.dll")] public static extern bool SetWindowPos(System.IntPtr h, System.IntPtr after, int x, int y, int cx, int cy, uint flags);'
$prevFg = [UeEd.W]::GetForegroundWindow()
$p = Start-Process -FilePath $exe -ArgumentList $a -WindowStyle $style -PassThru
$style = $Placement
Info ('launched pid ' + $p.Id + ' (' + $style + ')')
Write-Output ('EDITOR_PID=' + $p.Id)

$py = Find-Python
if (-not $py) { Info 'no Python found to run the MCP handshake check; poll the port yourself'; exit 0 }
$t0 = Get-Date
$moved = ($Placement -ne 'offscreen')
function Move-Offscreen {
  if ($script:moved) { return }
  try { $p.Refresh() } catch { return }
  $h = $p.MainWindowHandle
  if ($h -eq [IntPtr]::Zero) { return }
  Add-Type -AssemblyName System.Windows.Forms
  $vs = [System.Windows.Forms.SystemInformation]::VirtualScreen
  # SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
  [void][UeEd.W]::SetWindowPos($h, [IntPtr]::Zero, $vs.Right + 64, $vs.Top + 32, 0, 0, 0x0001 -bor 0x0004 -bor 0x0010)
  if ($prevFg -ne [IntPtr]::Zero) { [void][UeEd.W]::SetForegroundWindow($prevFg) }
  $script:moved = $true
  Info 'editor window moved beside the visible desktop (-Placement visible to see it)'
}
while (((Get-Date) - $t0).TotalSeconds -lt $WaitSec) {
  Move-Offscreen
  if ($p.HasExited) { Write-Output ('NOT READY: the editor exited (code ' + $p.ExitCode + ') - read <project>\Saved\Logs\<name>.log'); exit 3 }
  # only trust a handshake when the listener belongs to the editor we just started
  $o = Port-Owner $Port
  if (-not $o -or $o.Pid -ne $p.Id) { Start-Sleep -Milliseconds 500; continue }
  $r = & $py -I $mcpPy --port $Port wait --for 15 2>&1
  Move-Offscreen
  if ("$r" -match 'READY after') {
    for ($i = 0; $i -lt 20 -and -not $moved; $i++) { Start-Sleep -Milliseconds 500; Move-Offscreen }
    Write-Output ('READY after ' + [int]((Get-Date) - $t0).TotalSeconds + 's on port ' + $Port + ' (pid ' + $p.Id + ')'); exit 0
  }
}
Write-Output ('NOT READY after ' + $WaitSec + 's: still loading/compiling shaders, or a modal dialog is open (missing modules? restore packages?). Check the window title / log.')
exit 3
