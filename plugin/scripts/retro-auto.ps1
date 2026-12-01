#requires -Version 5.1
<#
  Weekly retro for one project, run by the Task Scheduler task "Weekly retro - <key>" (install-tasks.ps1).

  retro-auto.ps1 -Project <key> [-DryRun] [-Model opus] [-ClaudeArgs '--permission-mode','acceptEdits']

  1. digest.py (no Claude call) boils the last 7 days of that project's transcripts into runs/<key>-<date>.md.
  2. No sessions -> log, done.
  3. Otherwise open ONE Claude session in a Windows Terminal tab running "/weekly-retro <key> <digest>":
     through the project's launcher when projects.json names one, else plain `claude` in its root.
     Only between -FromHour and -ToHour; outside those hours it logs and exits (the task's
     StartWhenAvailable catches up the next time the machine is on).
  The skill is invoked as /weekly-retro when installed in ~/.claude/skills, else as the plugin's
  /retro-kit:weekly-retro. Log: retro-auto.log next to this file (last 500 lines).
#>
param(
  [Parameter(Mandatory)][string]$Project,
  [switch]$DryRun,
  [string]$Model = 'opus',
  [string[]]$ClaudeArgs = @(),
  [int]$FromHour = 8,
  [int]$ToHour = 23
)

$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$log  = Join-Path $here 'retro-auto.log'
function Log([string]$m) {
  $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  [$Project] $m"
  if (-not $DryRun) { Add-Content -Path $log -Value $line -Encoding UTF8 }
  $line
}
function Q([string]$s) { "'" + $s.Replace("'", "''") + "'" }

$cfg = (Get-Content (Join-Path $here 'projects.json') -Raw -Encoding UTF8 | ConvertFrom-Json).$Project
if (-not $cfg) { Log "unknown project (see projects.json)"; exit 1 }

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { Log 'python not found on PATH'; exit 1 }
$env:PYTHONIOENCODING = 'utf-8'
$digest = Join-Path $here ("runs\{0}-{1}.md" -f $Project, (Get-Date -Format 'yyyy-MM-dd'))
$out = & $py -I (Join-Path $here 'digest.py') $Project --out $digest 2>&1 | Out-String
$code = $LASTEXITCODE
Log "digest exit=$code : $($out.Trim())"

if ($code -eq 0) { Log 'no sessions this week -- no session opened'; exit 0 }
if ($code -ne 10) { Log 'digest FAILED -- no session opened'; exit 1 }

$h = (Get-Date).Hour
if ($h -lt $FromHour -or $h -ge $ToHour) { Log "outside $FromHour-$ToHour h -- no session opened"; exit 0 }

$skill = if (Test-Path (Join-Path $env:USERPROFILE '.claude\skills\weekly-retro\SKILL.md')) { '/weekly-retro' } else { '/retro-kit:weekly-retro' }
$prompt = "$skill $Project $digest"
$flags = (@('--model', $Model) + $ClaudeArgs | ForEach-Object { Q $_ }) -join ' '
$strip = "Get-ChildItem Env: | Where-Object { (`$_.Name -like 'CLAUDE_CODE_*' -and `$_.Name -ne 'CLAUDE_CODE_OAUTH_TOKEN') -or `$_.Name -in 'CLAUDE_PID','CLAUDE_EFFORT' } | ForEach-Object { Remove-Item `"Env:`$(`$_.Name)`" }"
if ($cfg.launcher) {
  $launcher = if (Test-Path $cfg.launcher) { $cfg.launcher } else { Join-Path $env:USERPROFILE ".local\bin\$($cfg.launcher)" }
  if (-not (Test-Path $launcher)) { Log "launcher missing: $launcher"; exit 1 }
  $cmd = "$strip; & $(Q $launcher) $flags $(Q $prompt)"
} else {
  $cmd = "$strip; Set-Location $(Q $cfg.root); claude $flags $(Q $prompt)"
}
if ($DryRun) { Log "would run: $cmd"; exit 0 }

try {
  $wtArgs = @('-w', '0', 'new-tab', '--title', "retro $Project", '-d', $cfg.root, 'powershell', '-NoExit', '-ExecutionPolicy', 'Bypass',
              '-EncodedCommand', [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd)))
  $throttle = Join-Path $env:USERPROFILE '.local\bin\wt-throttle.ps1'   # windows-terminal/ in this repo
  if (Test-Path $throttle) { . $throttle; Invoke-WtNewTab -WtArgs $wtArgs }
  else { & (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\wt.exe') @wtArgs }
  Log "opened /weekly-retro session ($Model)"
} catch { Log "spawn FAILED: $($_.Exception.Message)" }

Get-ChildItem (Join-Path $here 'runs') -Filter '*.md' -ErrorAction SilentlyContinue |
  Where-Object LastWriteTime -lt (Get-Date).AddDays(-90) | Remove-Item -Force -ErrorAction SilentlyContinue
if (Test-Path $log) {
  $lines = @(Get-Content $log)
  if ($lines.Count -gt 500) { $lines[-500..-1] | Set-Content -Path $log -Encoding UTF8 }
}
