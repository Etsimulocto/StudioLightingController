# BloomCore Solar Light Mini: per-user Windows startup installer.
# Run from PowerShell; no admin required. -Remove disables future launches.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$startup = [Environment]::GetFolderPath('Startup')
$link = Join-Path $startup 'BloomCore Solar Light Mini.lnk'
$watcher = Join-Path $PSScriptRoot 'plug_watch.py'
if ($Remove) {
    if (Test-Path $link) { Remove-Item -LiteralPath $link }
    Write-Host 'Auto-launch removed. Stop any running watcher separately.'
    return
}
$python = (& py -c "import sys; print(sys.executable)").Trim()
if ($LASTEXITCODE -ne 0 -or !(Test-Path $python)) { throw 'Python launcher unavailable' }
& $python -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
if (!(Test-Path $pythonw)) { throw 'pythonw.exe not found' }
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = '"' + $watcher + '"'
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Auto-launch Solar Light Mini on verified USB connection'
$shortcut.Save()
Start-Process -FilePath $pythonw -ArgumentList ('"' + $watcher + '"') -WorkingDirectory $PSScriptRoot
Write-Host 'Solar Light Mini auto-launch installed for this Windows user and started now.'
