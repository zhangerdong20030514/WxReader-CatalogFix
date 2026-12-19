# This check only runs on disposable CI machines, never inside the app or setup.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Use a disposable Actions runner.' }
$folder = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft\EdgeWebView\Application'
if (Get-ChildItem -LiteralPath $folder -Filter msedgewebview2.exe -File -Recurse -ErrorAction SilentlyContinue) {
    Write-Output 'WebView2 already installed.'
    exit 0
}
$installer = Join-Path $env:RUNNER_TEMP 'MicrosoftEdgeWebview2Setup.exe'
Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $installer
$signer = Get-AuthenticodeSignature -LiteralPath $installer
if ($signer.Status -ne 'Valid' -or $signer.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
    throw 'WebView2 installer must be signed by Microsoft.'
}
$process = Start-Process -FilePath $installer -WindowStyle Hidden -ArgumentList '/silent','/install' -Wait -PassThru
if ($process.ExitCode -ne 0) { throw 'WebView2 installation failed.' }
