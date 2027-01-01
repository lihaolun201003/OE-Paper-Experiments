param([Parameter(Mandatory=$true)][string]$File)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$source=[System.IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $File).Path)
try {
    function Read-OoxmlPart([string]$part) {
        $item=$source.GetEntry($part)
        if (!$item){ throw ('Missing '+$part) }
        $sr=[System.IO.StreamReader]::new($item.Open())
        try { return [xml]$sr.ReadToEnd() } finally { $sr.Dispose() }
    }
    $book=Read-OoxmlPart 'xl/workbook.xml'
    $styles=Read-OoxmlPart 'xl/styles.xml'
    $view=$book.workbook.bookViews.workbookView
    if ($view -and [int]$view.activeTab -gt 0){ throw 'Opening sheet is not the summary' }
    $n=0
    foreach($record in $book.workbook.sheets.sheet) {
        $n++
        $xml=Read-OoxmlPart ('xl/worksheets/sheet'+$n+'.xml')
        $ws=$xml.worksheet
        $ids=@('sheetPr','dimension','sheetViews','sheetFormatPr','cols','sheetData','sheetCalcPr','sheetProtection','protectedRanges','scenarios','autoFilter','sortState','dataConsolidate','customSheetViews','mergeCells','phoneticPr','conditionalFormatting','dataValidations','hyperlinks','printOptions','pageMargins','pageSetup','headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','smartTags','drawing','legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst')
        $i=-1
        foreach($elem in $ws.ChildNodes){
            $j=[array]::IndexOf($ids,$elem.LocalName)
            if($j -lt $i -or ($j -eq $i -and $elem.LocalName -ne 'conditionalFormatting')){ throw ('Wrong worksheet XML element order '+$record.name+' '+$elem.LocalName) }
            $i=$j
        }
        if (($ws.SelectNodes("*[local-name()='sheetViews']/*[local-name()='sheetView']/*[local-name()='pane']")).Count -gt 1){throw 'Duplicate pane'}
        $errors=$ws.SelectNodes("//*[local-name()='c' and @t='e']")
        if ($errors.Count){throw ('Cached cell errors '+$record.name+' '+$errors.Count)}
        $empty=$ws.SelectNodes("//*[local-name()='c'][*[local-name()='f'] and not(*[local-name()='v'])]")
        if ($empty.Count){throw ('No value cached '+$record.name+' '+$empty.Count)}
        $nr=$ws.SelectNodes("//*[local-name()='f']").Count
        $cell=$ws.SelectSingleNode("//*[local-name()='c' and @r='B9']")
        if ($cell){
            $font=$styles.styleSheet.fonts.font[[int]$styles.styleSheet.cellXfs.xf[[int]$cell.s].fontId]
            if ($font.sz.val -ne '10'){throw ('Unexpected body font size '+$record.name+' '+$font.sz.val)}
        }
        $pane=$ws.sheetViews.sheetView.pane
        $paneAddress=if($pane){$pane.topLeftCell}else{'--'}
        Write-Output ('Sheet '+$n+' '+$record.name+' formulas='+$nr+' pane='+$paneAddress)
    }
    if ($n -notin @(13,14)) {throw 'Unexpected sheet count'}
    if ($source.Entries.FullName -match 'xl/drawings/|xl/charts/'){ throw 'Unexpected drawings or charts' }
} finally { $source.Dispose() }

