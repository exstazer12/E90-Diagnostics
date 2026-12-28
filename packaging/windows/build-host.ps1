$ErrorActionPreference = 'Stop'
$root = Join-Path $PWD 'build/webview'
$bin = Join-Path $PWD 'dist/webview'
New-Item -ItemType Directory -Force $root,$bin | Out-Null
$version = '1.0.2903.40'
Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$version/microsoft.web.webview2.$version.nupkg" -OutFile "$root/sdk.zip"
if ((Get-FileHash "$root/sdk.zip").Hash -ne 'ef128016dd1e51c59178c827ed5b8aa3322c57afa8675d930f8109505542ad74') { throw 'Unexpected WebView2 SDK digest' }
Expand-Archive "$root/sdk.zip" "$root/sdk" -Force
Copy-Item "$root/sdk/lib/net462/Microsoft.Web.WebView2.Core.dll","$root/sdk/lib/net462/Microsoft.Web.WebView2.WinForms.dll","$root/sdk/runtimes/win-x86/native/WebView2Loader.dll" $bin
Copy-Item "$root/sdk/LICENSE.txt" "$bin/WebView2-LICENSE.txt"
& "$env:WINDIR/Microsoft.NET/Framework/v4.0.30319/csc.exe" /nologo /target:exe /platform:x86 /out:"$bin/WinterHost.exe" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:"$bin/Microsoft.Web.WebView2.Core.dll" /reference:"$bin/Microsoft.Web.WebView2.WinForms.dll" packaging/windows/WinterHost.cs
if ($LASTEXITCODE) { throw 'WebView2 build failed' }

Invoke-WebRequest "https://go.microsoft.com/fwlink/p/?LinkId=2124703" -OutFile "$root/MicrosoftEdgeWebview2Setup.exe"
$signature = Get-AuthenticodeSignature "$root/MicrosoftEdgeWebview2Setup.exe"
if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation,') { throw "WebView2 bootstrapper signature failed" }
