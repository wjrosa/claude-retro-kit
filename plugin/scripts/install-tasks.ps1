#requires -Version 5.1
<#
  (Re)register the Windows Task Scheduler tasks of claude-retro-kit:
    - "Weekly retro - <key>": one per project in projects.json, on its "slot" (e.g. "Monday 10:20"),
      runs retro-auto.ps1 -Project <key>
    - "Token diet": the 1st of every month at -DietTime, runs diet-auto.ps1

  install-tasks.ps1 [-Retro] [-Diet] [-DietTime 10:00] [-Model opus] [-DryRun]   (no -Retro/-Diet = both)
  install-tasks.ps1 -Remove                                                       (delete all of them)
  Pause one:  Disable-ScheduledTask 'Weekly retro - my-game'

  Logged-on user, interactive (wt.exe needs the desktop), catch-up run if the machine was off or asleep,
  allowed on battery. The digest/audit takes seconds and opens a session only when there is something to do.
  Registered from XML: New-ScheduledTaskTrigger has no monthly trigger.
#>
param([switch]$Retro, [switch]$Diet, [string]$DietTime = '10:00', [string]$Model, [switch]$Remove, [switch]$DryRun)

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$user = "$env:USERDOMAIN\$env:USERNAME"
if (-not $Retro -and -not $Diet) { $Retro = $true; $Diet = $true }

function Task-Xml([string]$desc, [string]$trigger, [string]$script, [string]$scriptArgs) {
  $d = [Security.SecurityElement]::Escape($desc)
  @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>$d</Description></RegistrationInfo>
  <Triggers>$trigger</Triggers>
  <Principals><Principal id="Author"><UserId>$user</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT10M</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>conhost.exe</Command>
      <Arguments>--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "$script"$scriptArgs</Arguments>
      <WorkingDirectory>$HOME</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"@
}

function Register([string]$name, [string]$xml) {
  if ($DryRun) { "[dry-run] would register '$name'"; return }
  Register-ScheduledTask -TaskName $name -Xml $xml -Force | Out-Null
  "registered '$name' next=$((Get-ScheduledTaskInfo -TaskName $name).NextRunTime)"
}

$modelArg = if ($Model) { " -Model $Model" } else { '' }

if ($Remove) {
  Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -like 'Weekly retro - *' -or $_.TaskName -eq 'Token diet' } |
    Where-Object { ($_.Actions | ForEach-Object Arguments) -match [regex]::Escape($here) } | ForEach-Object {
      if ($DryRun) { "[dry-run] would remove '$($_.TaskName)'" }
      else { Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false; "removed '$($_.TaskName)'" }
    }
  return
}

if ($Retro) {
  $cfgPath = Join-Path $here 'projects.json'
  if (-not (Test-Path $cfgPath)) { Write-Warning "no $cfgPath - run install.py first (it generates one)"; }
  else {
    $cfg = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($p in $cfg.PSObject.Properties | Where-Object { $_.Name -notlike '_*' }) {
      $key = $p.Name; $c = $p.Value
      $day, $time = $c.slot -split ' '
      $hh, $mm = $time -split ':'
      $start = (Get-Date -Hour ([int]$hh) -Minute ([int]$mm) -Second 0).ToString('yyyy-MM-ddTHH:mm:ss')
      $trigger = "<CalendarTrigger><StartBoundary>$start</StartBoundary><Enabled>true</Enabled><ScheduleByWeek><DaysOfWeek><$day /></DaysOfWeek><WeeksInterval>1</WeeksInterval></ScheduleByWeek></CalendarTrigger>"
      $xml = Task-Xml "Weekly retro for $($c.name) (claude-retro-kit): digest.py boils the last 7 days of Claude Code sessions down and opens a weekly-retro session when there were any." $trigger (Join-Path $here 'retro-auto.ps1') " -Project $key$modelArg"
      Register "Weekly retro - $key" $xml   # the key is unique; display names may repeat
    }
  }
}

if ($Diet) {
  $hh, $mm = $DietTime -split ':'
  $start = (Get-Date -Day 1 -Hour ([int]$hh) -Minute ([int]$mm) -Second 0).ToString('yyyy-MM-ddTHH:mm:ss')
  $months = '<January/><February/><March/><April/><May/><June/><July/><August/><September/><October/><November/><December/>'
  $trigger = "<CalendarTrigger><StartBoundary>$start</StartBoundary><Enabled>true</Enabled><ScheduleByMonth><DaysOfMonth><Day>1</Day></DaysOfMonth><Months>$months</Months></ScheduleByMonth></CalendarTrigger>"
  $xml = Task-Xml 'Token diet (claude-retro-kit): audit.py measures oversized skills/memories/CLAUDE.md and opens a token-diet session when anything is over the limits.' $trigger (Join-Path $here 'diet-auto.ps1') ''
  Register 'Token diet' $xml
}
