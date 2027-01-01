param([string]$Runtime = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt\dependencies\node')
$ErrorActionPreference='Stop'
$deps=Join-Path $Runtime 'node_modules'
$app=Join-Path $Runtime 'bin\node.exe'
if (!(Test-Path -LiteralPath $app)) {throw 'Specify Codex Node runtime directory via -Runtime.'}
$env:ARTIFACT_TOOL_DOCS=Join-Path $deps '@oai\artifact-tool\docs\spreadsheets'
$junction=Join-Path $PSScriptRoot 'node_modules'
if (!(Test-Path -LiteralPath $junction)) {
    New-Item -ItemType Junction -Path $junction -Target $deps|Out-Null
}
if ((Get-Item -LiteralPath $junction).Target -ne $deps) {throw 'Verify runtime junction.'}
& $app '--max-old-space-size=600' (Join-Path $PSScriptRoot 'build.mjs')
if($LASTEXITCODE -ne 0){throw 'Workbook build failed.'}
$xlsx=Join-Path (Split-Path -Parent $PSScriptRoot) 'outputs\01a2cede-1c0e-7703-ac8b-84fb928d8152\Fig5_性能差距与补充实验.xlsx'
& (Join-Path $PSScriptRoot 'check.ps1') -File $xlsx

