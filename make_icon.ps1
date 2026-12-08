# Builds icon.ico (EXE) and frontend/public/favicon.ico from the pixel logo.
# The logo's frame and margins are cropped away so the hat fills the icon square, and
# every size is drawn pixel by pixel (nearest neighbour) from the original 48px art,
# so Windows never has to rescale (blur) it: crisp at any taskbar or desktop scale.
# Usage: pwsh -File make_icon.ps1
Add-Type -AssemblyName System.Drawing

$root = $PSScriptRoot
$logo = [System.Drawing.Bitmap]::FromFile("$root\frontend\src\assets\app-logo.png")
$scale = $logo.Width / 48          # app-logo.png is the 48px art enlarged 4x
# Crop box in native 48px art: the hat, feather and book, without the gold frame
$cropX = 5; $cropY = 3; $cropSize = 40

# Read the native pixels once (centre of each enlarged block)
$native = New-Object 'System.Drawing.Color[,]' $cropSize, $cropSize
for ($y = 0; $y -lt $cropSize; $y++) {
    for ($x = 0; $x -lt $cropSize; $x++) {
        $px = [int](($cropX + $x) * $scale + $scale / 2)
        $py = [int](($cropY + $y) * $scale + $scale / 2)
        $native[$x, $y] = $logo.GetPixel($px, $py)
    }
}
$logo.Dispose()

function New-IconPng([int]$size) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    for ($y = 0; $y -lt $size; $y++) {
        $sy = [Math]::Min($cropSize - 1, [int][Math]::Floor($y * $cropSize / $size))
        for ($x = 0; $x -lt $size; $x++) {
            $sx = [Math]::Min($cropSize - 1, [int][Math]::Floor($x * $cropSize / $size))
            $bmp.SetPixel($x, $y, $native[$sx, $sy])
        }
    }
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

# Every size Windows asks for at 100%–300% display scale, plus exact multiples of the 40px art
$sizes = @(16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 120, 128, 160, 200, 240, 256)
Write-Ico "$root\icon.ico" $sizes
Write-Ico "$root\frontend\public\favicon.ico" $sizes
"icon.ico and favicon.ico written"
