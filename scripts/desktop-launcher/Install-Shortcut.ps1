$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$iconPath = Join-Path $PSScriptRoot 'AgNobet.ico'
# Retain the project's sentinel/orbit logo inside a navy and turquoise shield.
$frames = @()
foreach ($size in @(16,24,32,48,64,128,256)) {
    $bitmap = New-Object Drawing.Bitmap($size,$size)
    $g = [Drawing.Graphics]::FromImage($bitmap)
    $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.ScaleTransform(($size/256.0),($size/256.0))
    $g.Clear([Drawing.Color]::Transparent)
    $shield = New-Object Drawing.Drawing2D.GraphicsPath
    $shield.AddBezier(128,12,160,36,194,40,222,43)
    $shield.AddBezier(222,43,227,144,203,202,128,244)
    $shield.AddBezier(128,244,53,202,29,144,34,43)
    $shield.AddBezier(34,43,62,40,96,36,128,12)
    $shield.CloseFigure()
    $navy = New-Object Drawing.SolidBrush([Drawing.ColorTranslator]::FromHtml('#091b34'))
    $edge = New-Object Drawing.Pen([Drawing.ColorTranslator]::FromHtml('#25d9cf'),7)
    $g.FillPath($navy,$shield)
    $g.DrawPath($edge,$shield)
    $link = New-Object Drawing.Pen([Drawing.Color]::FromArgb(95,37,217,207),2.5)
    $g.DrawLine($link,70,156,128,119); $g.DrawLine($link,128,119,185,155); $g.DrawLine($link,70,156,128,192); $g.DrawLine($link,185,155,128,192)
    $teal = New-Object Drawing.SolidBrush([Drawing.ColorTranslator]::FromHtml('#25d9cf'))
    foreach ($pt in @(@(70,156),@(185,155),@(128,192))) { $g.FillEllipse($teal,($pt[0]-5),($pt[1]-5),10,10) }
    # Orbit and central sentinel follow apps/web/src/components/shell/logo.tsx.
    $g.TranslateTransform(128,110); $g.RotateTransform(-28)
    $orbit = New-Object Drawing.Pen([Drawing.ColorTranslator]::FromHtml('#25d9cf'),6)
    $g.DrawEllipse($orbit,-70,-35,140,70)
    $g.ResetTransform(); $g.ScaleTransform(($size/256.0),($size/256.0))
    $white = New-Object Drawing.SolidBrush([Drawing.ColorTranslator]::FromHtml('#effaff'))
    $g.FillEllipse($white,105,87,46,46)
    $g.FillEllipse($teal,180,68,18,18)
    $stream = New-Object IO.MemoryStream
    $bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
    $frames += ,@{Size=$size;Bytes=$stream.ToArray()}
    $stream.Dispose(); $white.Dispose(); $orbit.Dispose(); $teal.Dispose(); $link.Dispose(); $edge.Dispose(); $navy.Dispose(); $shield.Dispose(); $g.Dispose(); $bitmap.Dispose()
}
$stream = [IO.File]::Create($iconPath)
$writer = New-Object IO.BinaryWriter($stream)
try {
    $writer.Write([uint16]0); $writer.Write([uint16]1); $writer.Write([uint16]$frames.Count)
    $offset = 6 + 16*$frames.Count
    foreach ($frame in $frames) {
        $dimension = $frame.Size % 256
        $writer.Write([byte]$dimension); $writer.Write([byte]$dimension)
        $writer.Write([byte]0); $writer.Write([byte]0); $writer.Write([uint16]1); $writer.Write([uint16]32)
        $writer.Write([uint32]$frame.Bytes.Length); $writer.Write([uint32]$offset)
        $offset += $frame.Bytes.Length
    }
    foreach ($frame in $frames) { $writer.Write([byte[]]$frame.Bytes) }
} finally { $writer.Dispose(); $stream.Dispose() }
# Windows Known Folder follows OneDrive and other Desktop redirections.
$desktop = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
if (!$desktop -or !(Test-Path -LiteralPath $desktop)) { throw 'Windows masaustu klasoru bulunamadi.' }
$shortcutPath = Join-Path $desktop 'AğNöbet.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
# ExecutionPolicy affects only this process, never the machine/user policy.
$shortcut.Arguments = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $PSScriptRoot 'Launch-AgNobet.ps1') + '"'
$shortcut.WorkingDirectory = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$shortcut.IconLocation = "$iconPath,0"
$shortcut.Description = 'AğNöbet — Yerel servisleri hazırla ve Google Chrome ile aç'
$shortcut.WindowStyle = 1
$shortcut.Save()
Write-Output $shortcutPath
