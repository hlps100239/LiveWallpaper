# Install lively\ as a new Lively Wallpaper library entry and put it on EVERY screen (Windows, Lively from the
# Microsoft Store).  Run it in the user's own PowerShell (an agent's sandboxed shell may see a virtualised
# %LOCALAPPDATA%):   powershell -ExecutionPolicy Bypass -File .\apply_lively.ps1
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'lively'
$pkg = Get-ChildItem "$env:LOCALAPPDATA\Packages" -Directory -Filter '*LivelyWallpaper*' | Select-Object -First 1
if (-not $pkg) { throw 'Lively Wallpaper (Microsoft Store) is not installed.' }
$L = Join-Path $pkg.FullName 'LocalCache\Local\Lively Wallpaper'
$name = [IO.Path]::GetRandomFileName()
$dst = "$L\Library\wallpapers\$name"
New-Item -ItemType Directory $dst | Out-Null
'LivelyInfo.json', 'index.html', 'thumbnail.jpg', 'wallpaper.mp4' | ForEach-Object { Copy-Item (Join-Path $src $_) $dst }
Get-Process Lively.Watchdog, Lively, Lively.Player.WebView2 -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
$f = "$L\WallpaperLayout.json"
if (Test-Path $f) {
  $s = [IO.File]::ReadAllText($f) -replace 'wallpapers\\\\[a-z0-9]{8}\.[a-z0-9]{3}', "wallpapers\\$name"
  [IO.File]::WriteAllText($f, $s)
}
Start-Process "shell:AppsFolder\$($pkg.Name)!App"
Start-Sleep 8
$n = if (Test-Path $f) { ([regex]::Matches([IO.File]::ReadAllText($f), [regex]::Escape($name))).Count } else { 0 }
"installed $name, screens pointing at it: $n"
if ($n -eq 0) { 'No screen had a library wallpaper yet: open Lively once, pick this wallpaper on each screen, then rerun for later versions.' }
"files: " + ((Get-ChildItem $dst).Name -join ', ')
