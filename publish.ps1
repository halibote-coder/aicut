param([Parameter(Mandatory=$true)][version]$Version)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
function Invoke-Checked([string]$Exe,[string[]]$Params){
 & $Exe @Params
 if($LASTEXITCODE){throw "$Exe failed"}
}
if($Version.ToString() -notmatch '^\d+\.\d+\.\d+$' -or $Version -le [version](Get-Content version -Raw).Trim()){throw 'Use a higher X.Y.Z version'}
if((git status --porcelain)){throw 'Review and commit your code first'}
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'version'),$Version.ToString())
$py="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"
if(!(Test-Path $py)){$py='python'}
Invoke-Checked $py @('package.py')
& .\sign.ps1
Invoke-Checked git @('add','--','version','app.sig')
Invoke-Checked git @('commit','-m',"Release $Version")
Invoke-Checked git @('tag',"v$Version")
Invoke-Checked git @('push','--atomic','origin','main',"v$Version")