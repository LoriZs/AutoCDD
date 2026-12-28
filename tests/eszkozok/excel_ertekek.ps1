# Az Excel által számolt értékek kiolvasása (csak olvasásra nyitja meg a munkafüzetet).
# Használat: powershell -File excel_ertekek.ps1 <munkafüzet> <kimenet.json>
param([string]$Munkafuzet, [string]$Kimenet)
$x = New-Object -ComObject Excel.Application
$x.DisplayAlerts = $false
try {
    $wb = $x.Workbooks.Open($Munkafuzet, 0, $true)
    $x.CalculateFull()
    $u = $wb.Worksheets.Item("Ügyfelek")
    $fej = @{}
    foreach ($c in 1..60) { $v = $u.Cells.Item(3, $c).Text; if ($v) { $fej[$v] = $c } }
    $a = $fej["Ügyfél-azonosító"]; $aq = $fej["Teendők"]; $ap = $fej["Állapot"]
    $sorok = @()
    for ($r = 4; $r -le 503; $r++) {
        $az = $u.Cells.Item($r, $a).Text
        if ($az) { $sorok += [pscustomobject]@{ azonosito = $az; allapot = $u.Cells.Item($r, $ap).Text; teendok = $u.Cells.Item($r, $aq).Text } }
    }
    $t = $wb.Worksheets.Item("Teendők")
    $szamlalok = [ordered]@{}
    foreach ($c in 1..6) { $szamlalok[$t.Cells.Item(4, $c).Text] = $t.Cells.Item(5, $c).Text }
    $wb.Close($false)
    [pscustomobject]@{ ugyfelek = $sorok; szamlalok = $szamlalok } | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 $Kimenet
} finally { $x.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($x) }
