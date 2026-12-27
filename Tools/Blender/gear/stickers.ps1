# Draws the sticker sheets of every bat (transparent PNG). All names and marks are invented.
# Sheets are in millimetres: face and back 108 x 560, edge 40 x 560, y down from the shoulder to the toe.
param([string]$Out)
Add-Type -AssemblyName System.Drawing
$KX = 5.0; $KY = 3.5
function Col($h, $a = 255) { $c = [Drawing.ColorTranslator]::FromHtml($h); [Drawing.Color]::FromArgb($a, $c.R, $c.G, $c.B) }
function Sheet($w) { $b = New-Object Drawing.Bitmap ([int]($w * $KX)), 1960, ([Drawing.Imaging.PixelFormat]::Format32bppArgb); $g = [Drawing.Graphics]::FromImage($b)
  $g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAliasGridFit'; $g.PixelOffsetMode = 'HighQuality'; $g.ScaleTransform($KX, $KY); @{b = $b; g = $g } }
function Pts($a) { $l = New-Object 'Drawing.PointF[]' ($a.Count / 2); for ($i = 0; $i -lt $l.Length; $i++) { $l[$i] = New-Object Drawing.PointF ([single]$a[2 * $i]), ([single]$a[2 * $i + 1]) }; , $l }
function Poly($g, $col, $a) { $br = New-Object Drawing.SolidBrush $col; $g.FillPolygon($br, (Pts $a)); $br.Dispose() }
function Line($g, $col, $w, $a) { $p = New-Object Drawing.Pen $col, ([single]$w); $p.LineJoin = 'Round'; $g.DrawLines($p, (Pts $a)); $p.Dispose() }
function Grad($g, $c1, $c2, $path, $y0, $y1) { $br = New-Object Drawing.Drawing2D.LinearGradientBrush (New-Object Drawing.PointF 0, ($y0 - 1)), (New-Object Drawing.PointF 0, ($y1 + 1)), $c1, $c2; $g.FillPath($br, $path); $br.Dispose() }
# text along the bat, reading from toe to shoulder; h = letter height in mm, len = wanted length in mm
function VText($g, $t, $font, $cx, $cy, $h, $len, $fill, $edge, $ew) {
  $p = New-Object Drawing.Drawing2D.GraphicsPath; $ff = New-Object Drawing.FontFamily $font
  $p.AddString($t, $ff, 1, 100, (New-Object Drawing.PointF 0, 0), [Drawing.StringFormat]::GenericTypographic); $r = $p.GetBounds()
  $m = New-Object Drawing.Drawing2D.Matrix; $m.Translate($cx, $cy); $m.Rotate(-90); $m.Scale($len / $r.Width, $h / $r.Height); $m.Translate(-$r.X - $r.Width / 2, -$r.Y - $r.Height / 2); $p.Transform($m)
  if ($ew -gt 0) { $pen = New-Object Drawing.Pen $edge, ([single]$ew); $pen.LineJoin = 'Round'; $g.DrawPath($pen, $p); $pen.Dispose() }
  $br = New-Object Drawing.SolidBrush $fill; $g.FillPath($br, $p); $br.Dispose() }
# kestrel mark: two swept wings
function Mark($g, $x, $y, $s, $col) { Poly $g $col @(($x), ($y + .55 * $s), ($x - .18 * $s), ($y), ($x - $s), ($y - .5 * $s), ($x - .55 * $s), ($y + .1 * $s), ($x - .28 * $s), ($y + .25 * $s))
  Poly $g $col @(($x), ($y + .55 * $s), ($x + .18 * $s), ($y), ($x + $s), ($y - .5 * $s), ($x + .55 * $s), ($y + .1 * $s), ($x + .28 * $s), ($y + .25 * $s)) }

function Motif($g, $kind, $c, $x0, $x1, $y0, $y1, $rnd) {
  $w = $x1 - $x0; $h = $y1 - $y0
  switch ($kind) {
    'flame' { foreach ($k in 0..2) { $col = @($c[1], $c[2], '#FFD766')[$k]; $n = 6 - $k; for ($i = 0; $i -lt $n; $i++) { $bx = $x0 + $w * ($i + .5) / $n; $bw = $w / $n * (1.05 - .3 * $k); $t = $y1 - $h * (.98 - .33 * $k) * (.55 + .45 * $rnd.NextDouble())
            $p = New-Object Drawing.Drawing2D.GraphicsPath; $lean = $bw * ($rnd.NextDouble() - .5); $p.AddBezier($bx - $bw / 2, $y1, $bx - $bw * .75, $y1 - $h * .35, $bx + $bw * .1, $y1 - $h * .45, $bx + $lean, $t); $p.AddBezier($bx + $lean, $t, $bx + $bw * .25, $y1 - $h * .3, $bx + $bw * .8, $y1 - $h * .3, $bx + $bw / 2, $y1); $p.CloseFigure()
            $br = New-Object Drawing.SolidBrush (Col $col 235); $g.FillPath($br, $p); $br.Dispose() } } }
    'shard' { for ($i = 0; $i -lt 26; $i++) { $x = $x0 + $w * $rnd.NextDouble(); $y = $y0 + $h * $rnd.NextDouble(); $s = 6 + 16 * $rnd.NextDouble(); $a = 70 + [int](130 * $rnd.NextDouble()); $q = @($c[1], $c[2], '#FFFFFF')[$i % 3]
          Poly $g (Col $q $a) @(($x), ($y - $s * 1.7), ($x + $s * .45), ($y - $s * .2), ($x + $s * .1), ($y + $s * 1.5), ($x - $s * .35), ($y + $s * .1)); Line $g (Col '#FFFFFF' 150) .35 @(($x), ($y - $s * 1.7), ($x + $s * .1), ($y + $s * 1.5)) } }
    'bolt' { foreach ($i in 0..2) { $x = $x0 + $w * (.2 + .3 * $i); $s = $h / 6.2; $y = $y0 + $h * .04 * $i; $a = @(($x + 9), ($y), ($x - 4), ($y + 2.7 * $s), ($x + 4), ($y + 2.5 * $s), ($x - 7), ($y + 5.9 * $s), ($x + 14), ($y + 1.9 * $s), ($x + 6), ($y + 2.1 * $s), ($x + 16), ($y)); $col = @($c[2], $c[1], $c[2])[$i]; Poly $g (Col $col 245) $a } }
    'scale' { $s = 9.0; for ($r = 0; $r * $s * .75 -lt $h + $s; $r++) { for ($q = -1; $q * $s -lt $w + $s; $q++) { $x = $x0 + ($q + .5 * ($r % 2)) * $s + $s / 2; $y = $y0 + $r * $s * .75; $col = if ((($r * 7 + $q * 3) % 5) -eq 0) { $c[2] } else { $c[1] }; $al = 120 + [int](110 * $rnd.NextDouble())
            Poly $g (Col $col $al) @(($x), ($y - $s * .55), ($x + $s * .44), ($y), ($x), ($y + $s * .62), ($x - $s * .44), ($y)); Line $g (Col '#EFFFE0' 90) .3 @(($x - $s * .44), ($y), ($x), ($y - $s * .55), ($x + $s * .44), ($y)) } } }
    'slash' { foreach ($i in 0..8) { $y = $y0 + $h * $i / 8; $t = 2 + 7 * $rnd.NextDouble(); $col = @($c[1], $c[2], '#0A0A10')[$i % 3]; Poly $g (Col $col 225) @(($x0 - 5), ($y + 30), ($x1 + 5), ($y - 12), ($x1 + 5), ($y - 12 + $t), ($x0 - 5), ($y + 30 + $t * .3)) } }
    'chev' { foreach ($i in 0..6) { $y = $y0 + $h * $i / 6.5; $m = ($x0 + $x1) / 2; $t = 5.5 - .6 * $i; $col = if ($i % 2) { $c[1] } else { $c[2] }; Poly $g (Col $col) @(($x0), ($y), ($m), ($y + 20), ($x1), ($y), ($x1), ($y + $t), ($m), ($y + 20 + $t), ($x0), ($y + $t)) } }
    'nova' { $cx = $x0 + $w * .5; $cy = $y0 + $h * .55; for ($i = 0; $i -lt 28; $i++) { $a = 2 * [math]::PI * $i / 28 + .1 * $rnd.NextDouble(); $r = 35 + 70 * $rnd.NextDouble(); $d = .035; $col = @($c[1], $c[2], '#FFFFFF')[$i % 3]; Poly $g (Col $col 200) @(($cx), ($cy), ($cx + $r * [math]::Cos($a - $d)), ($cy + $r * [math]::Sin($a - $d)), ($cx + $r * [math]::Cos($a + $d)), ($cy + $r * [math]::Sin($a + $d))) }
        for ($i = 0; $i -lt 40; $i++) { $q = .5 + 1.4 * $rnd.NextDouble(); $br = New-Object Drawing.SolidBrush (Col '#FFFFFF' 220); $g.FillEllipse($br, [single]($x0 + $w * $rnd.NextDouble()), [single]($y0 + $h * $rnd.NextDouble()), [single]$q, [single]$q); $br.Dispose() } }
    default { foreach ($i in 0..2) { $y = $y0 + $h * (.55 + .15 * $i); $q = @($c[1], $c[2], $c[1])[$i]; Poly $g (Col $q) @(($x0), ($y + 14), ($x1), ($y), ($x1), ($y + 6), ($x0), ($y + 20)) } }
  } }

$bats = @(
  @{id = 'club'; n = 'CLUB'; m = 'plain'; c = @('#14284B', '#C8102E', '#F2F2F2'); t = '#FFFFFF' }
  @{id = 'ember'; n = 'EMBER'; m = 'flame'; c = @('#2A0606', '#E63B0B', '#FF9E1B'); t = '#FFFFFF' }
  @{id = 'frostline'; n = 'FROSTLINE'; m = 'shard'; c = @('#0B3C74', '#38B6F1', '#BDEBFF'); t = '#FFFFFF' }
  @{id = 'stormbird'; n = 'STORMBIRD'; m = 'bolt'; c = @('#17181C', '#FFFFFF', '#FFD400'); t = '#FFD400' }
  @{id = 'serpent'; n = 'SERPENT'; m = 'scale'; c = @('#06281A', '#0E8F4C', '#A6E22E'); t = '#E9FFC9' }
  @{id = 'shadow'; n = 'SHADOW'; m = 'slash'; c = @('#15101F', '#6C2BD9', '#B78CFF'); t = '#FFFFFF' }
  @{id = 'crown'; n = 'CROWN'; m = 'chev'; c = @('#0D0D0F', '#8E6A1D', '#E9C565'); t = '#F3D98B' }
  @{id = 'nova'; n = 'NOVA'; m = 'nova'; c = @('#3A0B5E', '#FF2E93', '#22E0D6'); t = '#FFFFFF' })
foreach ($b in $bats) {
  $rnd = New-Object Random 11; $dk = Col $b.c[0]; $dk2 = [Drawing.Color]::FromArgb(255, [int]($dk.R * .55), [int]($dk.G * .55), [int]($dk.B * .55)); $tx = Col $b.t; $ac = Col $b.c[2]
  # face: one panel under the shoulders, the middle and toe stay bare willow
  $s = Sheet 108; $g = $s.g; $p = New-Object Drawing.Drawing2D.GraphicsPath; $p.AddPolygon((Pts @(3, 62, 105, 62, 105, 236, 54, 262, 3, 236))); Grad $g $dk2 $dk $p 62 262
  $st = $g.Save(); $g.SetClip($p); Motif $g $b.m $b.c 3 105 120 262 $rnd; $g.Restore($st)
  Line $g $ac 1.3 @(3, 62, 105, 62, 105, 236, 54, 262, 3, 236, 3, 62)
  VText $g 'KESTREL' 'Arial Black' 54 160 27 150 $tx $dk2 5; Mark $g 54 78 17 $ac
  VText $g $b.n 'Bahnschrift' 95 160 6 62 $tx $dk2 1.6
  $s.b.Save("$Out\$($b.id)_face.png"); $g.Dispose(); $s.b.Dispose()
  # back: a long label over the spine, one badge near the toe
  $s = Sheet 108; $g = $s.g; $p = New-Object Drawing.Drawing2D.GraphicsPath; $p.AddPolygon((Pts @(14, 96, 54, 74, 94, 96, 94, 392, 54, 420, 14, 392))); Grad $g $dk $dk2 $p 74 420
  $st = $g.Save(); $g.SetClip($p); if ($b.m -in 'flame', 'plain') { Motif $g $b.m $b.c 14 94 260 420 $rnd } else { Motif $g $b.m $b.c 14 94 74 420 $rnd }; $g.Restore($st)
  Line $g $ac 1.3 @(14, 96, 54, 74, 94, 96, 94, 392, 54, 420, 14, 392, 14, 96)
  VText $g $b.n 'Impact' 54 246 40 250 $tx $dk2 6
  $p = New-Object Drawing.Drawing2D.GraphicsPath; $p.AddEllipse(36, 448, 36, 36); Grad $g $dk $dk2 $p 448 484; $pn = New-Object Drawing.Pen $ac, 1.2; $g.DrawEllipse($pn, 36, 448, 36, 36); $pn.Dispose(); Mark $g 54 464 12 $ac
  $s.b.Save("$Out\$($b.id)_back.png"); $g.Dispose(); $s.b.Dispose()
  $s = Sheet 40; $g = $s.g; Poly $g $dk @(5, 190, 35, 176, 35, 420, 5, 434); Line $g $ac 1 @(5, 190, 35, 176, 35, 420, 5, 434, 5, 190); VText $g $b.n 'Impact' 20 305 17 170 $tx $dk2 0
  $s.b.Save("$Out\$($b.id)_edge.png"); $g.Dispose(); $s.b.Dispose() }
# gold print of the ball
foreach ($q in @(@('a', 'KESTREL', 'FOUR PIECE  156 g'), @('b', 'MATCH', 'HAND STITCHED'))) {
  $b = New-Object Drawing.Bitmap 1024, 512; $g = [Drawing.Graphics]::FromImage($b); $g.Clear('Black'); $g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAlias'
  $f = New-Object Drawing.StringFormat; $f.Alignment = 'Center'; $w = [Drawing.Brushes]::White
  Mark $g 512 90 90 ([Drawing.Color]::White); $g.DrawString($q[1], (New-Object Drawing.Font 'Georgia', 118, 1, 2), $w, 512, 165, $f); $g.DrawString($q[2], (New-Object Drawing.Font 'Georgia', 52, 1, 2), $w, 512, 325, $f); $g.DrawArc((New-Object Drawing.Pen $w, 8), 212, 330, 600, 130, 20, 140)
  $b.Save("$Out\ball_$($q[0]).png"); $g.Dispose(); $b.Dispose() }
'STICKERS OK'
