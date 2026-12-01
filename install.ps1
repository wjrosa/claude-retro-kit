# Installs claude-retro-kit without the plugin system (Windows PowerShell 5.1+ or pwsh).
#   One line:      irm https://raw.githubusercontent.com/wjrosa/claude-retro-kit/main/install.ps1 | iex
#   With options:  & ([scriptblock]::Create((irm https://raw.githubusercontent.com/wjrosa/claude-retro-kit/main/install.ps1))) --dry-run
#   From a clone:  .\install.ps1 [--dry-run | --uninstall [--purge]]
$ErrorActionPreference = 'Stop'
$zipUrl = 'https://github.com/wjrosa/claude-retro-kit/archive/refs/heads/main.zip'

$py = $null
foreach ($c in @(@('py', '-3'), @('python'), @('python3'))) {
  try {
    $exe = $c[0]; $pre = @($c | Select-Object -Skip 1)
    $v = & $exe @pre -c "import sys; print(sys.version_info >= (3, 8))" 2>$null
    if ($v -eq 'True') { $py = $c; break }
  } catch {}
}
if (-not $py) { throw 'Python 3.8+ not found. Install it from https://www.python.org/downloads/ and run this again.' }

$installer = if ($PSScriptRoot) { Join-Path $PSScriptRoot 'plugin\scripts\install.py' } else { $null }
$tmp = $null
if (-not $installer -or -not (Test-Path $installer)) {
  $tmp = Join-Path ([IO.Path]::GetTempPath()) ('claude-retro-kit-' + [guid]::NewGuid().ToString('N'))
  New-Item -ItemType Directory -Path $tmp | Out-Null
  Invoke-WebRequest -Uri $zipUrl -OutFile (Join-Path $tmp 'src.zip') -UseBasicParsing
  Expand-Archive (Join-Path $tmp 'src.zip') -DestinationPath $tmp
  $installer = (Get-ChildItem $tmp -Recurse -Filter install.py | Where-Object { $_.FullName -match 'plugin[\\/]scripts' } | Select-Object -First 1).FullName
}
try {
  $exe = $py[0]; $pre = @($py | Select-Object -Skip 1)
  & $exe @pre $installer @args
} finally {
  if ($tmp) { Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue }
}
