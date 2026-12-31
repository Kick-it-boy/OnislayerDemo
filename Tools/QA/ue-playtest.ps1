# ue-playtest.ps1 - play the game the way a user does and photograph it: start it in a real window (editor binary -game, or
# the packaged exe), wait for the first real frame, then run a small script of key presses / clicks / waits / screenshots.
# Works for ANY project (Blueprint-only or C++, no capture hook needed) and for packaged builds, on Windows (it posts input
# to the game window; on other systems use the game's own -QASteps driver). ASCII only (PowerShell 5.1).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File ue-playtest.ps1 -Project <X.uproject> [-Map /Game/Maps/Main]
#              -Steps "wait 2; shot start; hold W 3; shot driving; down W; hold D 1.5; up W; shot turn; shots 3 1"
#   powershell ... -File ue-playtest.ps1 -Exe <Build\Windows\X.exe> -Steps "..."          (the packaged game)
#
# Steps (separated by ';' or new lines; keys: A-Z 0-9 Space Enter Esc Tab Shift Ctrl Up Down Left Right F1-F12 Backspace):
#   wait <sec>              let the game run
#   shot [label]            screenshot -> shot_NN_<label>.png
#   shots <n> <sec> [label] n screenshots, <sec> apart
#   record <sec> <fps> [label] capture the window for <sec> at <fps> and encode rec_NN_<label>.mp4 with ffmpeg
#                           (frames stay in rec_NN_<label>\ when ffmpeg is missing) - the gameplay clip a brief asks for
#   key <KEY> [sec]         press and release (held <sec>, default 0.1)
#   hold <K1+K2> <sec>      hold one or more keys together for <sec>, then release
#   down <KEY> / up <KEY>   hold a key across later steps (all keys are released at the end anyway)
#   click <x> <y>           left click at client position (0..1 = fraction of the window, >1 = pixels) - menus, buttons, attack/fire
#   rclick <x> <y>          right click (aim, secondary action)
# Keys are POSTED to the game window: the game does not need focus, the user's keyboard is never touched. Mouse LOOK
# (camera rotation from mouse movement) cannot be driven this way - test camera behaviour with keys/gamepad bindings, or
# with fixed views (ue-capture.ps1 -Maps + qa_camera_variants.py).
#
# The window is placed beside the visible desktop by default (-Placement offscreen) so it does not cover the user's work;
# -Placement corner puts it at the top-left of the primary screen. Output: PNGs, sheet.png, numeric checks (shot-stats.py),
# the game log's errors and materials drawn as the default material, the telemetry checks of stall_points.py (stalls, and
# characters left in their reference pose) when the game prints TEL lines, RESULT line. Only processes of THIS run are
# stopped (matched by the unique -abslog path).
#
# -LogGrep <regex>: numbers instead of guesses. Let the game print what defines the behaviour every ~0.5 s to the LOG only
# (Blueprint Print String with Print to Screen off and Print to Log on, or UE_LOG), e.g. "TEL speed=.. pos=.. state=..",
# and pass -LogGrep "TEL ". Matching lines are printed after the run (first 20 + last 40). Step lines carry the UTC time
# [HH.mm.ss] the game log uses, so you can tell which step produced which values.
param(
  [string]$Project = '',
  [string]$Exe = '',
  [string]$Map = '',
  [string]$Steps = 'wait 2; shots 4 2',
  [string]$OutDir = '',
  [string]$ExtraArgs = '',
  [int]$Width = 1280,
  [int]$Height = 720,
  [ValidateSet('offscreen', 'corner')][string]$Placement = 'offscreen',
  [int]$StartTimeoutSec = 300,   # first launch of a project compiles shaders: give it minutes
  [double]$Settle = 2,           # extra seconds after the first real frame before the steps start
  [switch]$Sound,
  [string]$LogGrep = '',          # regex: print the game-log lines that match (telemetry your game prints, see above)
  [string]$EngineRoot = ''
)
$ErrorActionPreference = 'Stop'
# env-repair: some agent shells start PowerShell without ProgramFiles/ProgramData/... - restore them from the OS
foreach ($kv in @(@('ProgramFiles','ProgramFiles'), @('ProgramFiles(x86)','ProgramFilesX86'), @('ProgramData','CommonApplicationData'),
                  @('LOCALAPPDATA','LocalApplicationData'), @('APPDATA','ApplicationData'), @('windir','Windows'), @('SystemRoot','Windows'),
                  @('USERPROFILE','UserProfile'))) {
  if (-not [Environment]::GetEnvironmentVariable($kv[0])) { $v = [Environment]::GetFolderPath($kv[1]); if ($v) { [Environment]::SetEnvironmentVariable($kv[0], $v) } }
}
if ($PSVersionTable.PSEdition -eq 'Desktop') { $env:PSModulePath = (Join-Path $env:windir 'System32\WindowsPowerShell\v1.0\Modules') }
function Info([string]$m) { Write-Output ('[playtest] ' + $m) }
# Git Bash (and the bash bundled with agent apps) rewrites an argument that starts with '/' into a path under its install:
# /Game/Maps/Main -> C:/.../git/Game/Maps/Main. The engine then silently opens the default map. Undo it.
function Repair-UPath([string]$p) {
  if ($p -and $p -match '^[A-Za-z]:/(?:[^/]+/)*?[Gg]it/(?:usr/)?(?<rest>[A-Za-z0-9_]+/.+)$' -and -not (Test-Path -LiteralPath $p)) {
    $r = '/' + $Matches['rest']; Write-Host ('note: "' + $p + '" was rewritten by the shell; using ' + $r); return $r
  }
  return $p
}
$Map = Repair-UPath $Map

Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;
public static class PT {
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
  [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] static extern void mouse_event(uint flags, int dx, int dy, uint data, UIntPtr extra);
  public static void Look(IntPtr h, int dx, int dy) { SetForegroundWindow(h); System.Threading.Thread.Sleep(120); mouse_event(0x0001, dx, dy, 0, UIntPtr.Zero); }
  [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
  public static IntPtr Find(uint[] pids) {
    var set = new HashSet<uint>(pids); IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => {
      uint p; GetWindowThreadProcessId(h, out p);
      if (set.Contains(p) && IsWindowVisible(h)) { var sb = new StringBuilder(64); GetClassName(h, sb, 64); if (sb.ToString() == "UnrealWindow") { found = h; return false; } }
      return true; }, IntPtr.Zero);
    return found;
  }
  public static void Move(IntPtr h, int x, int y) { SetWindowPos(h, IntPtr.Zero, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010); } // NOSIZE|NOZORDER|NOACTIVATE
  // returns "W H mean std" of the captured client area, or "" when nothing could be captured
  public static string Shot(IntPtr h, string file) {
    RECT rc; if (!GetClientRect(h, out rc)) return "";
    int w = rc.R - rc.L, ht = rc.B - rc.T; if (w <= 8 || ht <= 8) return "";
    using (var bmp = new Bitmap(w, ht, PixelFormat.Format32bppArgb)) {
      using (var g = Graphics.FromImage(bmp)) { var dc = g.GetHdc(); bool ok = PrintWindow(h, dc, 3); g.ReleaseHdc(dc); if (!ok) return ""; }
      double s = 0, s2 = 0; int n = 0;
      for (int y = ht / 20; y < ht; y += Math.Max(1, ht / 24)) for (int x = w / 20; x < w; x += Math.Max(1, w / 32)) {
        var c = bmp.GetPixel(x, y); double v = 0.299 * c.R + 0.587 * c.G + 0.114 * c.B; s += v; s2 += v * v; n++; }
      double mean = s / n, std = Math.Sqrt(Math.Max(0, s2 / n - mean * mean));
      if (!string.IsNullOrEmpty(file)) bmp.Save(file, ImageFormat.Png);
      return w + " " + ht + " " + mean.ToString("F1") + " " + std.ToString("F1");
    }
  }
  static readonly HashSet<uint> Extended = new HashSet<uint> { 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E };
  public static void Key(IntPtr h, uint vk, bool down) {
    uint sc = MapVirtualKey(vk, 0);
    long lp = 1 | ((long)sc << 16);
    if (Extended.Contains(vk)) lp |= 1L << 24;
    if (!down) lp |= (1L << 30) | (1L << 31);
    PostMessage(h, down ? 0x100u : 0x101u, (IntPtr)vk, (IntPtr)lp);
  }
  public static bool Click(IntPtr h, double fx, double fy, bool right) {
    RECT rc; if (!GetClientRect(h, out rc)) return false;
    int x = fx <= 1.0 ? (int)(fx * (rc.R - rc.L)) : (int)fx, y = fy <= 1.0 ? (int)(fy * (rc.B - rc.T)) : (int)fy;
    IntPtr lp = (IntPtr)((y << 16) | (x & 0xFFFF));
    PostMessage(h, 0x200, IntPtr.Zero, lp); System.Threading.Thread.Sleep(60);
    PostMessage(h, right ? 0x204u : 0x201u, (IntPtr)(right ? 2 : 1), lp); System.Threading.Thread.Sleep(90);
    PostMessage(h, right ? 0x205u : 0x202u, IntPtr.Zero, lp);
    return true;
  }
}
'@

$vkMap = @{ SPACE = 0x20; ENTER = 0x0D; RETURN = 0x0D; ESC = 0x1B; ESCAPE = 0x1B; TAB = 0x09; SHIFT = 0xA0; LSHIFT = 0xA0; RSHIFT = 0xA1
            CTRL = 0xA2; CONTROL = 0xA2; LCTRL = 0xA2; UP = 0x26; DOWN = 0x28; LEFT = 0x25; RIGHT = 0x27; BACKSPACE = 0x08; DELETE = 0x2E
            HOME = 0x24; END = 0x23; PAGEUP = 0x21; PAGEDOWN = 0x22; INSERT = 0x2D }
function Get-VK([string]$k) {
  $u = $k.Trim().ToUpper()
  if ($vkMap.ContainsKey($u)) { return [uint32]$vkMap[$u] }
  if ($u -match '^[A-Z0-9]$') { return [uint32][char]$u }
  if ($u -match '^F([1-9]|1[0-2])$') { return [uint32](0x6F + [int]$Matches[1]) }
  throw ('unknown key "' + $k + '" (use A-Z 0-9 Space Enter Esc Tab Shift Ctrl Up Down Left Right F1-F12 Backspace)')
}

# ---- what to run
if ($Exe) {
  $Exe = (Resolve-Path $Exe).Path
  $exePath = $Exe; $argv = @()
  if ($Map) { $argv += $Map }
  $base = Split-Path $Exe -Parent
  if (-not $OutDir) { $OutDir = Join-Path $base ('PlaytestQA\' + (Get-Date -Format 'yyyyMMdd-HHmmss')) }
} else {
  if (-not $Project) { throw 'pass -Project <X.uproject> or -Exe <packaged game>' }
  $Project = (Resolve-Path $Project).Path
  if (-not $EngineRoot) {
    $assoc = "$((Get-Content $Project -Raw | ConvertFrom-Json).EngineAssociation)"
    $cands = @((Join-Path $env:ProgramFiles ('Epic Games\UE_' + $assoc)))
    $dat = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
    if (Test-Path $dat) { try { $cands += (Get-Content $dat -Raw | ConvertFrom-Json).InstallationList | ForEach-Object { $_.InstallLocation } } catch {} }
    foreach ($c in $cands) { if ($c -and (Test-Path (Join-Path $c 'Engine\Binaries\Win64\UnrealEditor.exe'))) { $EngineRoot = $c; break } }
  }
  if (-not $EngineRoot) { throw 'engine not found; pass -EngineRoot' }
  $exePath = Join-Path $EngineRoot 'Engine\Binaries\Win64\UnrealEditor.exe'
  $argv = @('"' + $Project + '"')
  if ($Map) { $argv += $Map }
  $argv += @('-game', '-DisablePython')   # the editor binary would otherwise run engine startup Python (noise, not the game)
  if (-not $OutDir) { $OutDir = Join-Path (Split-Path $Project -Parent) ('Saved\QA\playtest-' + (Get-Date -Format 'yyyyMMdd-HHmmss')) }
}
New-Item -ItemType Directory -Force $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path
$log = Join-Path $OutDir 'game.log'

Add-Type -AssemblyName System.Windows.Forms
$vs = [System.Windows.Forms.SystemInformation]::VirtualScreen
if ($Placement -eq 'offscreen') { $wx = $vs.Right + 64; $wy = $vs.Top + 32 } else { $wx = 32; $wy = 32 }
$argv += @(('-ResX=' + $Width), ('-ResY=' + $Height), '-windowed', ('-WinX=' + $wx), ('-WinY=' + $wy), '-NoSplash', '-unattended', '-nopause',
           '"-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False"',
           '-ModelContextProtocolPort=47831', ('-abslog="' + $log + '"'))
if (-not $Sound) { $argv += '-NoSound' }
if ($ExtraArgs) { $argv += $ExtraArgs }

$prevFg = [PT]::GetForegroundWindow()
Info ('launching ' + [IO.Path]::GetFileName($exePath) + ' ' + ($argv -join ' '))
$proc = Start-Process -FilePath $exePath -ArgumentList ($argv -join ' ') -PassThru
$t0 = Get-Date

function Get-RunPids {
  $ids = @([uint32]$proc.Id)
  try {
    Get-CimInstance Win32_Process -OperationTimeoutSec 15 -ErrorAction Stop |
      Where-Object { $_.CommandLine -and $_.CommandLine.Contains($log) } | ForEach-Object { $ids += [uint32]$_.ProcessId }
  } catch {}
  return [uint32[]]@($ids | Select-Object -Unique)
}
function Stop-Run {
  foreach ($id in (Get-RunPids)) { try { & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /T /F /PID $id 2>&1 | Out-Null } catch {} }
}
function Show-LogErrors {
  if (-not (Test-Path $log)) { Info 'no game log'; return }
  $e = @(Select-String -Path $log -Pattern 'Fatal error|Assertion failed|LogWindows: Error|LogScript: (Error|Warning)|Error: ' -ErrorAction SilentlyContinue |
         Where-Object { $_.Line -notmatch 'LogPython' })
  Info ('log: ' + $e.Count + ' error/script-warning lines (' + $log + ')')
  $e | Select-Object -First 10 | ForEach-Object { Write-Output ('  ' + $_.Line.Trim()) }
  # a material that fails to compile is only a Warning, and the game silently draws the default material instead
  # (no colour, no world position offset): report it with the reason the compiler gave
  $m = @(Select-String -Path $log -Pattern 'Failed to compile Material' -Context 0,3 -ErrorAction SilentlyContinue)
  if ($m.Count) {
    Info ('MATERIAL COMPILE FAILURES: ' + $m.Count + ' (default material drawn instead)')
    $m | Select-Object -First 3 | ForEach-Object { Write-Output ('  ' + $_.Line.Trim()); $_.Context.PostContext | ForEach-Object { Write-Output ('      ' + $_.Trim()) } }
  }
  # a material used on a kind of mesh it was not flagged for (skeletal, instanced, Nanite, spline ...) is drawn as the default
  # material in game - also only a Warning
  $u = @(Select-String -Path $log -Pattern 'missing usage flag' -ErrorAction SilentlyContinue)
  if ($u.Count) {
    $names = @($u | ForEach-Object {
      if ($_.Line -match 'applied to (?:skeletal |static )?mesh (/\S+)') { 'on ' + $Matches[1] }
      elseif ($_.Line -match 'Material (/\S+) missing usage flag (\w+)') { $Matches[1] + ' (' + $Matches[2] + ')' } } | Select-Object -Unique)
    Info ('MATERIAL USAGE FLAG MISSING: ' + $u.Count + ' lines - the default material is drawn instead: ' + (($names | Select-Object -First 6) -join ', '))
  }
}

# ---- wait for the window and a real frame
$hwnd = [IntPtr]::Zero; $pids = @(); $lastPidScan = [datetime]::MinValue; $ready = $false
try {
  while (((Get-Date) - $t0).TotalSeconds -lt $StartTimeoutSec) {
    if ($proc.HasExited -and -not (Get-RunPids | Where-Object { $_ -ne [uint32]$proc.Id })) {
      Info ('the game exited after ' + [int]((Get-Date) - $t0).TotalSeconds + ' s before showing a window (crash or bad arguments)'); Show-LogErrors
      Write-Output 'RESULT: failed (game exited before showing a window)'; exit 1
    }
    if (((Get-Date) - $lastPidScan).TotalSeconds -ge 3) { $pids = Get-RunPids; $lastPidScan = Get-Date }
    if ($hwnd -eq [IntPtr]::Zero) {
      $hwnd = [PT]::Find($pids)
      if ($hwnd -ne [IntPtr]::Zero) {
        Info ('window found after ' + [int]((Get-Date) - $t0).TotalSeconds + ' s')
        [PT]::Move($hwnd, $wx, $wy)
        if ($prevFg -ne [IntPtr]::Zero) { [void][PT]::SetForegroundWindow($prevFg) }   # give the user's focus back if the game took it
      }
    }
    if ($hwnd -ne [IntPtr]::Zero) {
      $st = [PT]::Shot($hwnd, $null)
      if ($st) { $f = $st -split ' '; if ([double]$f[3] -gt 4) { $ready = $true; break } }
    }
    Start-Sleep -Milliseconds 1000
  }
  if (-not $ready) {
    if ($hwnd -eq [IntPtr]::Zero) { Info 'no game window appeared' } else { Info 'the window never showed a non-uniform frame' }
    Show-LogErrors; Write-Output ('RESULT: failed (not ready after ' + $StartTimeoutSec + ' s)'); exit 1
  }
  Info ('first real frame after ' + [int]((Get-Date) - $t0).TotalSeconds + ' s')
  Start-Sleep -Milliseconds ([int]($Settle * 1000))

  # ---- run the steps
  $held = @{}; $n = 0
  function Take([string]$label) {
    $name = 'shot_{0:D2}' -f $script:n
    if ($label) { $name += '_' + ($label -replace '[^A-Za-z0-9_-]', '') }
    $file = Join-Path $OutDir ($name + '.png')
    $st = ''
    for ($i = 0; $i -lt 3 -and -not $st; $i++) { $st = [PT]::Shot($hwnd, $file); if (-not $st) { Start-Sleep -Milliseconds 300 } }
    $script:n++
    if ($st) { $f = $st -split ' '; Info ('shot ' + $name + '.png  t=' + [int]((Get-Date) - $t0).TotalSeconds + 's  mean=' + $f[2] + ' std=' + $f[3]) }
    else { Info ('shot ' + $name + ' FAILED (window gone?)') }
  }
  function Record([double]$sec, [double]$fps, [string]$label) {
    $name = 'rec_{0:D2}_{1}' -f $script:n, $label
    $script:n++
    $dir = Join-Path $OutDir $name
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $iv = 1000.0 / [Math]::Max(1.0, $fps); $want = [int]($sec * $fps); $i = 0; $tStart = Get-Date; $fails = 0
    while ($i -lt $want) {
      $due = $tStart.AddMilliseconds($i * $iv); $gap = ($due - (Get-Date)).TotalMilliseconds
      if ($gap -gt 0) { Start-Sleep -Milliseconds ([int]$gap) }
      $st = [PT]::Shot($hwnd, (Join-Path $dir ('frame_{0:D4}.png' -f $i)))
      if (-not $st) { $fails++; if ($fails -gt 10) { break } }
      $i++
    }
    $got = @(Get-ChildItem $dir -Filter 'frame_*.png').Count
    $real = [Math]::Round($got / [Math]::Max(0.001, ((Get-Date) - $tStart).TotalSeconds), 1)
    $ff = (Get-Command ffmpeg -ErrorAction SilentlyContinue).Source
    if (-not $ff) {
      foreach ($root in @((Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'), 'C:\ffmpeg')) {
        if (Test-Path $root) { $h = Get-ChildItem $root -Recurse -Filter 'ffmpeg.exe' -ErrorAction SilentlyContinue | Select-Object -First 1; if ($h) { $ff = $h.FullName; break } }
      }
    }
    if ($ff -and $got -gt 1) {
      $mp4 = Join-Path $OutDir ($name + '.mp4')
      & $ff -y -loglevel error -framerate $fps -i (Join-Path $dir 'frame_%04d.png') -c:v libx264 -pix_fmt yuv420p -crf 23 -movflags +faststart $mp4
      if ((Test-Path $mp4) -and ((Get-Item $mp4).Length -gt 1000)) {
        Remove-Item $dir -Recurse -Force
        Info ('record ' + $name + '.mp4  ' + $got + ' frames at ' + $fps + ' fps = ' + [Math]::Round($got / $fps, 1) + ' s (captured at ' + $real + ' fps)')
        return
      }
      Info ('record ' + $name + ': ffmpeg failed, frames kept in ' + $dir)
    } else {
      Info ('record ' + $name + ': ' + $got + ' frames in ' + $dir + $(if (-not $ff) { ' (no ffmpeg: not encoded)' } else { '' }))
    }
  }
  foreach ($raw in ($Steps -split '[;\r\n]+')) {
    $s = $raw.Trim(); if (-not $s) { continue }
    if ($proc.HasExited -and -not (Get-RunPids | Where-Object { $_ -ne [uint32]$proc.Id })) { Info ('the game exited during: ' + $s); break }
    $tok = @($s -split '\s+'); $cmd = $tok[0].ToLower()
    switch ($cmd) {
      'wait'  { Start-Sleep -Milliseconds ([int]([double]$tok[1] * 1000)) }
      'shot'  { Take ($(if ($tok.Count -gt 1) { $tok[1] } else { '' })) }
      'shots' { $c = [int]$tok[1]; $iv = [double]$tok[2]; $lb = $(if ($tok.Count -gt 3) { $tok[3] } else { '' })
                for ($i = 0; $i -lt $c; $i++) { Take $lb; if ($i -lt $c - 1) { Start-Sleep -Milliseconds ([int]($iv * 1000)) } } }
      'record' { $sec = [double]$tok[1]; $fps = [double]$tok[2]; $lb = $(if ($tok.Count -gt 3) { $tok[3] -replace '[^A-Za-z0-9_-]', '' } else { 'clip' })
                 Record $sec $fps $lb }
      'key'   { $vk = Get-VK $tok[1]; $d = $(if ($tok.Count -gt 2) { [double]$tok[2] } else { 0.1 })
                [PT]::Key($hwnd, $vk, $true); Start-Sleep -Milliseconds ([int]($d * 1000)); [PT]::Key($hwnd, $vk, $false) }
      'hold'  { $vks = @($tok[1] -split '\+' | ForEach-Object { Get-VK $_ }); $d = [double]$tok[2]
                foreach ($vk in $vks) { [PT]::Key($hwnd, $vk, $true) }; Start-Sleep -Milliseconds ([int]($d * 1000))
                foreach ($vk in $vks) { if (-not $held.ContainsKey($vk)) { [PT]::Key($hwnd, $vk, $false) } } }
      'down'  { $vk = Get-VK $tok[1]; [PT]::Key($hwnd, $vk, $true); $held[$vk] = 1 }
      'up'    { $vk = Get-VK $tok[1]; [PT]::Key($hwnd, $vk, $false); $held.Remove($vk) }
      'look'  { [PT]::Look($hwnd, [int]$tok[1], [int]$tok[2]); Start-Sleep -Milliseconds 200; if ($prevFg -ne [IntPtr]::Zero) { [void][PT]::SetForegroundWindow($prevFg) } }
      'click' { [void][PT]::Click($hwnd, [double]$tok[1], [double]$tok[2], $false) }
      'rclick' { [void][PT]::Click($hwnd, [double]$tok[1], [double]$tok[2], $true) }
      default { throw ('unknown step "' + $s + '" (wait/shot/shots/record/key/hold/down/up/click/rclick)') }
    }
    if ($cmd -ne 'shot' -and $cmd -ne 'shots') { Info ('step: ' + $s + '  [' + (Get-Date).ToUniversalTime().ToString('HH.mm.ss') + ']') }
  }
  foreach ($vk in @($held.Keys)) { [PT]::Key($hwnd, [uint32]$vk, $false) }
} finally {
  Stop-Run
}

Show-LogErrors
if (Test-Path $log) {
  $lm = @(Select-String -Path $log -Pattern 'to LoadMap\((.+?)\)' -ErrorAction SilentlyContinue)
  if ($lm.Count) { Info ('map loaded: ' + (@($lm | ForEach-Object { $_.Matches[0].Groups[1].Value }) -join ' -> ') + $(if ($Map -and -not ($lm[-1].Line -match [regex]::Escape($Map))) { '   (NOT the -Map you asked for)' } else { '' })) }
}
if ($LogGrep -and (Test-Path $log)) {
  $m = @(Select-String -Path $log -Pattern $LogGrep -ErrorAction SilentlyContinue)
  Info ('log lines matching "' + $LogGrep + '": ' + $m.Count)
  $show = $m
  if ($m.Count -gt 60) { $show = @($m[0..19]) + @($m[($m.Count - 40)..($m.Count - 1)]) }
  $show | ForEach-Object { Write-Output ('  ' + $_.Line.Trim()) }
}
$pngs = @(Get-ChildItem $OutDir -Filter 'shot_*.png' -ErrorAction SilentlyContinue | Sort-Object Name)
Info ('screenshots: ' + $pngs.Count)
if ($pngs.Count -eq 0) { Write-Output 'RESULT: failed (no screenshots)'; exit 1 }
$stats = Join-Path (Split-Path $MyInvocation.MyCommand.Path -Parent) 'shot-stats.py'
$py = ''
foreach ($c in 'python', 'python3', 'py') { $cmd = Get-Command $c -ErrorAction SilentlyContinue; if ($cmd) { $v = (& $cmd.Source --version 2>&1 | Select-Object -First 1); if ("$v" -match '^Python 3\.') { $py = $cmd.Source; break } } }
if ($py -and (Test-Path $log) -and (Select-String -Path $log -Pattern 'TEL ' -SimpleMatch -Quiet)) {
  # the game's telemetry: where actors stall, and whether the characters animate (pose=)
  & $py -I (Join-Path (Split-Path $MyInvocation.MyCommand.Path -Parent) 'stall_points.py') $log | Where-Object { $_ -notmatch '^RESULT:' }
}
if ($py) { & $py -I $stats $OutDir --sheet (Join-Path $OutDir 'sheet.png') --cols 3 } else { Info 'no Python 3: skipped numeric checks and the contact sheet (look at the PNGs yourself)' }
Write-Output ('OUTDIR: ' + $OutDir)
Write-Output 'RESULT: ok'
