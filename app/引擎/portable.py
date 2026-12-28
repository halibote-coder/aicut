from learn import *
def pack(path):
 path=path.resolve()
 f=path/'draft_content.json';data=json.loads(f.read_text(encoding='utf8'))
 meta=path/'draft_meta_info.json';d=json.loads(meta.read_text(encoding='utf8'))
 now=time.time_ns()//1000
 d.update(draft_name=path.name,draft_fold_path=path.as_posix(),draft_root_path=path.parent.as_posix(),draft_id=data['id'],tm_duration=data['duration'],tm_draft_create=now,tm_draft_modified=now)
 dump(meta,d)
 (path/'导入草稿.ps1').write_text("""$ErrorActionPreference='Stop'
$root=Read-Host '输入剪映设置中显示的草稿根目录完整路径'
$root=(Resolve-Path -LiteralPath $root.Trim('"')).Path
$name=Split-Path $PSScriptRoot -Leaf
$dst=Join-Path $root $name
if(Test-Path -LiteralPath $dst){throw '存在同名草稿，已停止以免覆盖'}
New-Item -ItemType Directory -Path $dst | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Resources') -Destination $dst -Recurse
$enc=New-Object System.Text.UTF8Encoding($false)
foreach($file in 'draft_content.json','draft_meta_info.json'){
 $json=[IO.File]::ReadAllText((Join-Path $PSScriptRoot $file))
 $orig=([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'draft_meta_info.json')) | ConvertFrom-Json).draft_fold_path
 $json=$json.Replace($orig,$dst.Replace('\\','/')).Replace($orig.Replace('/','\\\\'),$dst.Replace('\\','\\\\'))
 $json=$json.Replace($orig.Substring(0,$orig.LastIndexOf('/')),$root.Replace('\\','/'))
 [IO.File]::WriteAllText((Join-Path $dst $file),$json,$enc)
}
Write-Output $dst
""",encoding='utf-8-sig')
if __name__=='__main__':
 for path in Path('剪映草稿').glob('*/draft_content.json'):pack(path.parent)

