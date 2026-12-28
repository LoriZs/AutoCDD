# Word-fájl megnyitása (csak olvasásra) és PDF-be mentése: ellenőrzi, hogy a Word hiba nélkül megnyitja.
# Használat: powershell -File word_pdf.ps1 <bemenet.docx> <kimenet.pdf>
param([string]$Bemenet, [string]$Kimenet)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
    $d = $w.Documents.Open($Bemenet, $false, $true)
    $d.ExportAsFixedFormat($Kimenet, 17)
    $d.Close($false)
} finally { $w.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($w) }
