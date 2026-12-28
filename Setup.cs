using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
class Setup {
static string Pick(string initial){
 using(Form f=new Form()){
 f.Text="映织 · 安装工作台"; f.StartPosition=FormStartPosition.CenterScreen;f.FormBorderStyle=FormBorderStyle.FixedDialog;
 f.MaximizeBox=false;f.MinimizeBox=false;f.AutoScaleMode=AutoScaleMode.Dpi;f.ClientSize=new System.Drawing.Size(570,294);
 f.Font=new System.Drawing.Font("Microsoft YaHei UI",10);
 Label title=new Label{Text="选择安装位置",Left=24,Top=23,Width=520,Height=35,Font=new System.Drawing.Font("Microsoft YaHei UI",15,System.Drawing.FontStyle.Bold)};
 TextBox path=new TextBox{Left=25,Top=76,Width=418,Text=initial};
 Button browse=new Button{Text="浏览…",Left=452,Top=72,Width=92,Height=34};
 browse.Click+=delegate{
 using(FolderBrowserDialog d=new FolderBrowserDialog()){
 d.Description="选择安装父目录，将在其中创建 YingzhiAicut 文件夹";
 if(Directory.Exists(Path.GetDirectoryName(initial)))d.SelectedPath=Path.GetDirectoryName(initial);
 if(d.ShowDialog(f)==DialogResult.OK)path.Text=Path.Combine(d.SelectedPath,"YingzhiAicut");
 }};
 Label note=new Label{Left=24,Top=121,Width=520,Height=100,Text="可直接编辑路径，或浏览选择安装父目录。请预留视频制作空间。\\n\\n需本机已登录 Codex。启动时检查更新。制作时会将标题、要求、风格偏好、转写和素材缩略图交给 Codex。".Replace("\\n","\n")};
 Button install=new Button{Text="开始安装",Left=423,Top=235,Width=120,Height=38};
 Button cancel=new Button{Text="取消",Left=310,Top=235,Width=100,Height=38,DialogResult=DialogResult.Cancel};
 install.Click+=delegate{
 try{
 string raw=path.Text.Trim().Trim('"');
 if(!System.Text.RegularExpressions.Regex.IsMatch(raw,@"^[A-Za-z]:[\\/]"))throw new IOException("请输入本机完整路径。");
 string dest=Path.GetFullPath(raw).TrimEnd('\\');
 if(dest.Length<4||dest.Length>125||File.Exists(dest))throw new IOException("请使用较短的本机子目录。");
 if(Directory.Exists(dest)){
 if(Directory.GetFileSystemEntries(dest).Length>0)throw new IOException("目录已有文件。请另选空目录，原安装可直接启动更新。");
 dest=Path.Combine(dest,"YingzhiAicut");
 path.Text=dest;MessageBox.Show(f,"将在所选目录下创建专用文件夹，请确认路径后再点开始安装。");return;
 }
 path.Text=dest;f.DialogResult=DialogResult.OK;
 }catch(Exception e){MessageBox.Show(f,e.Message,"请检查安装位置");}
 };
 f.Controls.AddRange(new Control[]{title,path,browse,note,install,cancel});f.AcceptButton=install;f.CancelButton=cancel;
 return f.ShowDialog()==DialogResult.OK?path.Text:null;
 }}

 [STAThread] static int Main(string[] args){
 bool test=args.Length==2 && args[0]=="/extract";
 string dir=test?Path.GetFullPath(args[1]):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"YingzhiAicut");
 Form progress=null;
 try{
 if(!test){Application.EnableVisualStyles();dir=Pick(dir);if(dir==null)return 1;}
 if(Directory.Exists(dir))throw new IOException("目录已存在，请使用原桌面快捷方式打开，启动时将自动检查更新。\n"+dir);
 if(!test){
 progress=new Form{Text="映织 · 正在安装",Width=450,Height=110,StartPosition=FormStartPosition.CenterScreen,ControlBox=false};
 progress.Controls.Add(new ProgressBar{Left=25,Top=26,Width=380,Height=18,Style=ProgressBarStyle.Marquee});
 progress.Show();Application.DoEvents();}
 string stage=dir+"-"+Guid.NewGuid().ToString("N");
 Directory.CreateDirectory(stage);
 using(Stream stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("bundle"))
 using(ZipArchive zip=new ZipArchive(stream,ZipArchiveMode.Read)){
 foreach(ZipArchiveEntry e in zip.Entries){
 string f=Path.GetFullPath(Path.Combine(stage,e.FullName));
 if(!f.StartsWith(stage+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new IOException();
 Directory.CreateDirectory(Path.GetDirectoryName(f));
 e.ExtractToFile(f);if(!test)Application.DoEvents();
 }}
 ProcessStartInfo start=new ProcessStartInfo(Path.Combine(stage,@"runtime\python.exe"),"-E -s -X utf8 boot.py --check");
 start.WorkingDirectory=stage;start.UseShellExecute=false;start.CreateNoWindow=true;
 using(Process p=Process.Start(start)){while(!p.WaitForExit(90)){if(!test)Application.DoEvents();}if(p.ExitCode!=0)throw new IOException("运行环境检查失败，请查看 "+stage+@"\error.log");}
 for(int i=0;;i++){try{Directory.Move(stage,dir);break;}catch(UnauthorizedAccessException){if(i>=20)throw;System.Threading.Thread.Sleep(500);}}
 if(test)return 0;
 progress.Close();
 dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
 foreach(Environment.SpecialFolder folder in new[]{Environment.SpecialFolder.DesktopDirectory,Environment.SpecialFolder.Programs}){
 dynamic link=shell.CreateShortcut(Path.Combine(Environment.GetFolderPath(folder),"映织口播工作台.lnk"));
 link.TargetPath=Path.Combine(dir,@"runtime\pythonw.exe");link.Arguments="-E -s -X utf8 boot.py";link.WorkingDirectory=dir;link.IconLocation="shell32.dll,115";link.Save();}
 Process.Start(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),"映织口播工作台.lnk"));
 return 0;
 }catch(Exception ex){if(test)File.WriteAllText(dir+".log",ex.ToString());else MessageBox.Show(ex.Message,"安装提示");return 2;}
 }
}
