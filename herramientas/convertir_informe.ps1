# Convierte las ecuaciones lineales (estilo "Ecuacion") en ecuaciones de Word, actualiza el índice,
# guarda el DOCX y exporta el PDF. Requiere Microsoft Word.
param([string]$Docx = (Join-Path $PSScriptRoot "..\informe\Informe_PDI_Luz_Urbana.docx"))
$Docx = (Resolve-Path $Docx).Path
$Pdf = [IO.Path]::ChangeExtension($Docx, ".pdf")
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
    $d = $w.Documents.Open($Docx)
    $rangos = @()
    foreach ($p in $d.Paragraphs) { if ($p.Style.NameLocal -eq "Ecuacion") { $rangos += $p.Range } }
    foreach ($r in $rangos) {
        $r.MoveEnd(1, -1) | Out-Null
        $m = $r.OMaths.Add($r)
        $m.OMaths.Item(1).BuildUp()
    }
    "Ecuaciones convertidas: $($rangos.Count)"
    $d.TablesOfContents.Item(1).Update()
    $d.Fields.Update() | Out-Null
    $d.Save()
    $d.ExportAsFixedFormat($Pdf, 17)
    "Paginas: $($d.ComputeStatistics(2))"
    $d.Close()
} finally { $w.Quit() }
"PDF: $Pdf"
