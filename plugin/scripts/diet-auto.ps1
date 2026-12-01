#requires -Version 5.1
<#
  Monthly token diet, run by the Task Scheduler task "Token diet" (install-tasks.ps1).

  diet-auto.ps1 [-DryRun] [-Model sonnet] [-ClaudeArgs '--permission-mode','acceptEdits']

  1. audit.py (no Claude call) measures oversized SKILL.md / memory / CLAUDE.md files and
     projects still listing skills scoped to other projects.
  2. Nothing actionable -> log "clean", done.
  3. Otherwise open ONE Claude session in a Windows Terminal tab running "/token-diet monthly run",
     between -FromHour and -ToHour; outside those hours it waits for the next start-when-available run.

  The skill is invoked as /token-diet when installed in ~/.claude/skills, else as the plugin's
  /retro-kit:token-diet. Log: diet-auto.log next to this file (last 500 lines).
#>
param(
  [switch]$DryRun,
  [string]$Model = 'sonnet',     # shrinking and condensing files; no deep reasoning needed
  [string[]]$ClaudeArgs = @(),
  [int]$FromHour = 8,
  [int]$ToHour = 23
)

$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$log  = Join-Path $here 'diet-auto.log'
function Log([string]$m) {
  $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $m"
  if (-not $DryRun) { Add-Content -Path $log -Value $line -Encoding UTF8 }
  $line
}
function Q([string]$s) { "'" + $s.Replace("'", "''") + "'" }

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { Log 'python not found on PATH'; exit 1 }
$env:PYTHONIOENCODING = 'utf-8'
$report = & $py (Join-Path $here 'audit.py') 2>&1 | Out-String
$code = $LASTEXITCODE
$summary = (($report -split "`r?`n") | Where-Object { $_ -match '^\S' }) -join '; '
Log "audit exit=$code : $summary"

if ($code -eq 0) { Log 'clean -- no session opened'; exit 0 }
if ($code -ne 10) { Log 'audit FAILED -- no session opened'; exit 1 }

$h = (Get-Date).Hour
if ($h -lt $FromHour -or $h -ge $ToHour) { Log "findings, but outside $FromHour-$ToHour h -- no session opened"; exit 0 }

$flags = (@('--model', $Model) + $ClaudeArgs | ForEach-Object { Q $_ }) -join ' '
$skill = if (Test-Path (Join-Path $env:USERPROFILE '.claude\skills\token-diet\SKILL.md')) { '/token-diet' } else { '/retro-kit:token-diet' }
# cwd = home (project-neutral); drop inherited CLAUDE_CODE_* env so the tab is a normal session.
$cmd = "Get-ChildItem Env: | Where-Object { (`$_.Name -like 'CLAUDE_CODE_*' -and `$_.Name -ne 'CLAUDE_CODE_OAUTH_TOKEN') -or `$_.Name -in 'CLAUDE_PID','CLAUDE_EFFORT' } | ForEach-Object { Remove-Item `"Env:`$(`$_.Name)`" }; " +
       "Set-Location `$HOME; claude $flags '$skill monthly run'"
if ($DryRun) { Log "would run: $cmd"; exit 0 }

try {
  $wtArgs = @('-w', '0', 'new-tab', '--title', 'token-diet', '-d', $HOME, 'powershell', '-NoExit', '-ExecutionPolicy', 'Bypass',
              '-EncodedCommand', [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd)))
  $throttle = Join-Path $env:USERPROFILE '.local\bin\wt-throttle.ps1'   # windows-terminal/ in this repo
  if (Test-Path $throttle) { . $throttle; Invoke-WtNewTab -WtArgs $wtArgs }
  else { & (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\wt.exe') @wtArgs }
  Log "opened $skill session"
} catch { Log "spawn FAILED: $($_.Exception.Message)" }

if (Test-Path $log) {
  $lines = @(Get-Content $log)
  if ($lines.Count -gt 500) { $lines[-500..-1] | Set-Content -Path $log -Encoding UTF8 }
}
