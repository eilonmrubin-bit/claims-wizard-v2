# Builds icon.ico (EXE) and frontend/public/favicon.ico from the pixel logo.
# The logo's frame and margins are cropped away so the hat fills the icon square.
# Usage: pwsh -File make_icon.ps1
Add-Type -AssemblyName System.Drawing

$root = $PSScriptRoot
$src = [System.Drawing.Bitmap]::FromFile("$root\frontend\src\assets\app-logo.png")
# Crop box in the 192px logo: the hat, feather and book, without the gold frame
$crop = New-Object System.Drawing.Rectangle 20, 12, 160, 160

function New-IconPng([int]$size) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    # Enlarging keeps hard pixel edges; shrinking smooths so small icons stay readable
    $g.InterpolationMode = if ($size -ge $crop.Width) { 'NearestNeighbor' } else { 'HighQualityBicubic' }
    $g.PixelOffsetMode = 'Half'
    $g.DrawImage($src, (New-Object System.Drawing.Rectangle 0, 0, $size, $size), $crop, 'Pixel')
    $g.Dispose()
    $ms = New-Object System.IO.MemoryStream
    $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    return , $ms.ToArray()
}

function Write-Ico([string]$path, [int[]]$sizes) {
    $images = foreach ($s in $sizes) { , (New-IconPng $s) }
    $out = New-Object System.IO.MemoryStream
    $w = New-Object System.IO.BinaryWriter $out
    $w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$sizes.Count)
    $offset = 6 + 16 * $sizes.Count
    for ($i = 0; $i -lt $sizes.Count; $i++) {
        $s = $sizes[$i]; $dim = if ($s -ge 256) { 0 } else { $s }
        $w.Write([byte]$dim); $w.Write([byte]$dim); $w.Write([byte]0); $w.Write([byte]0)
        $w.Write([uint16]1); $w.Write([uint16]32)
        $w.Write([uint32]$images[$i].Length); $w.Write([uint32]$offset)
        $offset += $images[$i].Length
    }
    foreach ($img in $images) { $w.Write($img) }
    $w.Flush()
    [System.IO.File]::WriteAllBytes($path, $out.ToArray())
}

Write-Ico "$root\icon.ico" @(16, 24, 32, 48, 64, 128, 256)
Write-Ico "$root\frontend\public\favicon.ico" @(16, 32, 48, 64)
$src.Dispose()
"icon.ico and favicon.ico written"
