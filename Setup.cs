using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
class Setup {
 [STAThread] static int Main(string[] args){
 bool test=args.Length==2 && args[0]=="/extract";
 string dir=test?Path.GetFullPath(args[1]):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"YingzhiAicut");
 try{
 if(Directory.Exists(dir))throw new IOException("目录已存在，请使用原桌面快捷方式打开，启动时将自动检查更新。\n"+dir);
 if(!test&&MessageBox.Show("安装映织口播工作台到\n"+dir+"\n\n请提前安装并登录 Codex。每次启动会检查 GitHub 更新。制作时会将转写、标题和素材缩略图提交给您登录的 Codex。继续安装？","映织 · 安装",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 1;
 string stage=dir+"-"+Guid.NewGuid().ToString("N");
 Directory.CreateDirectory(stage);
 using(Stream stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("bundle"))
 using(ZipArchive zip=new ZipArchive(stream,ZipArchiveMode.Read)){
 foreach(ZipArchiveEntry e in zip.Entries){
 string f=Path.GetFullPath(Path.Combine(stage,e.FullName));
 if(!f.StartsWith(stage+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new IOException();
 Directory.CreateDirectory(Path.GetDirectoryName(f));
 e.ExtractToFile(f);
 }}
 ProcessStartInfo start=new ProcessStartInfo(Path.Combine(stage,@"runtime\python.exe"),"-E -s -X utf8 boot.py --check");
 start.WorkingDirectory=stage;start.UseShellExecute=false;start.CreateNoWindow=true;
 using(Process p=Process.Start(start)){p.WaitForExit();if(p.ExitCode!=0)throw new IOException("运行环境检查失败，请查看 "+stage+@"\error.log");}
 for(int i=0;;i++){try{Directory.Move(stage,dir);break;}catch(UnauthorizedAccessException){if(i>=20)throw;System.Threading.Thread.Sleep(500);}}
 if(test)return 0;
 dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
 foreach(Environment.SpecialFolder folder in new[]{Environment.SpecialFolder.DesktopDirectory,Environment.SpecialFolder.Programs}){
 dynamic link=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(folder),"映织口播工作台.lnk"));
 link.TargetPath=Path.Combine(dir,@"runtime\pythonw.exe");link.Arguments="-E -s -X utf8 boot.py";link.WorkingDirectory=dir;link.IconLocation="shell32.dll,115";link.Save();}
 Process.Start(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"映织口播工作台.lnk"));
 return 0;
 }catch(Exception ex){if(test)File.WriteAllText(dir+".log",ex.ToString());else MessageBox.Show(ex.Message,"安装提示");return 2;}
 }
}
