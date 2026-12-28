$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$c=New-Object System.Security.Cryptography.CspParameters
$c.KeyContainerName='YingzhiAicutPublisher1'
$rsa=[System.Security.Cryptography.RSACryptoServiceProvider]::new(3072,$c)
$f=Join-Path $PSScriptRoot 'public.xml'
if((Test-Path $f) -and [IO.File]::ReadAllText($f) -ne $rsa.ToXmlString($false)){throw 'Signing key mismatch'}
[IO.File]::WriteAllText($f,$rsa.ToXmlString($false))
[IO.File]::WriteAllBytes((Join-Path $PSScriptRoot 'app.sig'),$rsa.SignData([IO.File]::ReadAllBytes((Join-Path $PSScriptRoot 'app.zip')),'SHA256'))