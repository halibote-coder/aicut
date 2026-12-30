using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly:AssemblyProduct("映织口播工作台安装程序")]
[assembly:AssemblyFileVersion("1.0.24.0")]
class Setup {
 static string DefaultPath(){return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"YingzhiStudio");}
 static string Check(string raw){
  if(!System.Text.RegularExpressions.Regex.IsMatch(raw,@"^[A-Za-z]:[\\/]"))throw new IOException("请输入本机完整路径。");
  string dir=Path.GetFullPath(raw).TrimEnd('\\');
  if(dir.Length<4||dir.Length>125||File.Exists(dir))throw new IOException("请使用较短的本机子目录。");
  string first=dir.Substring(3).Split('\\')[0].TrimEnd(' ','.');
  foreach(string blocked in new[]{"Program Files","Program Files (x86)","Windows","ProgramData","WindowsApps"})
   if(String.Equals(first,blocked,StringComparison.OrdinalIgnoreCase))throw new UnauthorizedAccessException("此位置属于系统保护目录。");
  if(Directory.Exists(dir)){
   if(Directory.GetFileSystemEntries(dir).Length>0)throw new IOException("该目录已有文件。请另选空目录。已安装的用户可以直接启动原程序更新。");
   dir=Path.Combine(dir,"YingzhiStudio");
  }
  if(dir.Length>125)throw new IOException("安装路径过长，请选择较短的目录。");
  string parent=Path.GetDirectoryName(dir);
  Directory.CreateDirectory(parent);
  string probe=Path.Combine(parent,".yz-"+Guid.NewGuid().ToString("N").Substring(0,12));
  Directory.CreateDirectory(probe);
  try{
   string f=Path.Combine(probe,"check.tmp");
   File.WriteAllText(f,"test");
   if(File.ReadAllText(f)!="test")throw new IOException("目录读写检查失败。");
   File.Move(f,f+".new");File.Delete(f+".new");
   Directory.Move(probe,probe+"x");probe+="x";
  }finally{try{Directory.Delete(probe);}catch{}}
  return dir;
 }
 static string Hint(Exception e){
  if(e is UnauthorizedAccessException)return "此目录不允许安装或更新。请使用当前用户默认目录，或选择有写入权限的普通文件夹。";
  return e.Message;
 }
 static bool Fallback(IWin32Window owner,Exception e){
  return MessageBox.Show(owner,Hint(e)+"\n\n是否切换到默认安装位置？\n"+DefaultPath(),"请选择其他安装位置",MessageBoxButtons.YesNo,MessageBoxIcon.Warning)==DialogResult.Yes;
 }
static void Repair(string dir){
 dir=Path.GetFullPath(dir);
 string lib=Path.Combine(dir,@"runtime\Lib");
 string target=Path.Combine(lib,"codex-rejected-cas.pem");
 if(!File.Exists(Path.Combine(dir,"Yingzhi.exe")) || !File.Exists(Path.Combine(dir,"version")) ||
    !File.Exists(Path.Combine(lib,"ssl.py")))throw new IOException("请选择已安装映织的目录。");
 if(File.Exists(target))throw new IOException("证书依赖已存在，无需修复。请重新打开映织检查更新。");
 using(var sha=System.Security.Cryptography.SHA256.Create())
 using(var src=File.OpenRead(Path.Combine(lib,"ssl.py"))){
  if(BitConverter.ToString(sha.ComputeHash(src)).Replace("-","")!="95480A05E5FA7C3BB21AD342E4657381C0EB3812E6B8A328A5AB3CCA8D16F993")
   throw new IOException("此运行库与修复文件不匹配，未改动原目录。");
 }
 using(Stream stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("bundle"))
 using(ZipArchive zip=new ZipArchive(stream,ZipArchiveMode.Read)){
  var entry=zip.GetEntry("runtime/Lib/codex-rejected-cas.pem");
  string tmp=target+"."+Guid.NewGuid().ToString("N");
  try{entry.ExtractToFile(tmp);File.Move(tmp,target);}
  finally{if(File.Exists(tmp))File.Delete(tmp);}
 }
}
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
 d.Description="选择安装父目录，将在其中创建 YingzhiStudio 文件夹";
 if(Directory.Exists(Path.GetDirectoryName(initial)))d.SelectedPath=Path.GetDirectoryName(initial);
 if(d.ShowDialog(f)==DialogResult.OK)path.Text=Path.Combine(d.SelectedPath,"YingzhiStudio");
 }};
 Label note=new Label{Left=24,Top=121,Width=520,Height=100,Text="新安装请选择空目录。旧版无法更新时，选择原安装目录，点击「修复更新」，保留原作品。\\n\\n需本机已登录 Codex。启动时检查更新。制作时会将标题、要求、风格偏好、转写和素材缩略图交给 Codex。".Replace("\\n","\n")};
 Button install=new Button{Text="开始安装",Left=423,Top=235,Width=120,Height=38};
 Button cancel=new Button{Text="取消",Left=310,Top=235,Width=100,Height=38,DialogResult=DialogResult.Cancel};
 Button reset=new Button{Text="使用默认目录",Left=24,Top=235,Width=150,Height=38};
 reset.Click+=delegate{path.Text=DefaultPath();};
 f.Controls.Add(reset);
 Button repair=new Button{Text="修复更新",Left=188,Top=235,Width=100,Height=38};
 repair.Click+=delegate{
  try{Repair(path.Text.Trim().Trim('"'));MessageBox.Show(f,"已补齐更新依赖。请关闭并重新打开映织，启动时会自动检查更新。");f.DialogResult=DialogResult.Cancel;}
  catch(Exception ex){MessageBox.Show(f,Hint(ex));}
 };
 f.Controls.Add(repair);
 install.Click+=delegate{
  try{
   path.Text=Check(path.Text.Trim().Trim('"'));
   f.DialogResult=DialogResult.OK;
  }catch(Exception e){if(Fallback(f,e))path.Text=DefaultPath();}
 };
 f.Controls.AddRange(new Control[]{title,path,browse,note,install,cancel});f.AcceptButton=install;f.CancelButton=cancel;
 return f.ShowDialog()==DialogResult.OK?path.Text:null;
 }}

 [STAThread] static int Main(string[] args){
 if(args.Length==2 && args[0]=="/repair"){try{Repair(args[1]);return 0;}catch{return 2;}}
 bool test=args.Length==2 && args[0]=="/extract";
 bool probe=args.Length==2 && args[0]=="/checkpath";
 if(probe){try{Check(args[1]);return 0;}catch(UnauthorizedAccessException){return 5;}catch{return 2;}}
 string dir=DefaultPath();
 if(!test)Application.EnableVisualStyles();
 while(true){
 Form progress=null;bool installed=false;
 try{
 if(test)dir=Check(args[1]);else{dir=Pick(dir);if(dir==null)return 1;}
 if(Directory.Exists(dir))throw new IOException("目录已存在，请使用原桌面快捷方式打开，启动时将自动检查更新。\n"+dir);
 if(!test){
 progress=new Form{Text="映织 · 正在安装",Width=450,Height=110,StartPosition=FormStartPosition.CenterScreen,ControlBox=false};
 progress.Controls.Add(new ProgressBar{Left=25,Top=26,Width=380,Height=18,Style=ProgressBarStyle.Marquee});
 progress.Show();Application.DoEvents();}
 string stage=Path.Combine(Path.GetDirectoryName(dir),".yz-"+Guid.NewGuid().ToString("N").Substring(0,16));
 Directory.CreateDirectory(stage);
 using(Stream stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("bundle"))
 using(ZipArchive zip=new ZipArchive(stream,ZipArchiveMode.Read)){
 foreach(ZipArchiveEntry e in zip.Entries){
 string f=Path.GetFullPath(Path.Combine(stage,e.FullName));
 if(!f.StartsWith(stage+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new IOException();
 Directory.CreateDirectory(Path.GetDirectoryName(f));
 e.ExtractToFile(f);if(!test)Application.DoEvents();
 }}
 // Move before running the embedded interpreter: loaded DLLs can lock the tree.
 for(int i=0;;i++){
  try{Directory.Move(stage,dir);break;}
  catch(IOException e){int code=e.HResult&65535;if(i>=20||(code!=5&&code!=32))throw;}
  catch(UnauthorizedAccessException){if(i>=20)throw;}
  System.Threading.Thread.Sleep(500);
 }
 try{
 ProcessStartInfo start=new ProcessStartInfo(Path.Combine(dir,@"runtime\python.exe"),"-E -s -X utf8 boot.py --check");
 start.WorkingDirectory=dir;start.UseShellExecute=false;start.CreateNoWindow=true;
 using(Process p=Process.Start(start)){while(!p.WaitForExit(90)){if(!test)Application.DoEvents();}if(p.ExitCode!=0)throw new IOException("运行环境检查失败，请查看 "+dir+@"\error.log");}
 }catch{
  try{Directory.Move(dir,stage);}catch{}
  throw;
 }
 installed=true;
 if(test)return 0;
 progress.Close();
 string exe=Path.Combine(dir,"Yingzhi.exe");
 using(Process links=Process.Start(exe,"/shortcuts")){
 links.WaitForExit();if(links.ExitCode!=0)MessageBox.Show("快捷方式创建失败。请从安装目录运行 Yingzhi.exe，点击恢复桌面图标。");
 }
 Process.Start(exe);
 return 0;
 }catch(Exception ex){
  if(progress!=null)progress.Close();
  if(test){Console.Error.WriteLine(Hint(ex));return 2;}
  if(installed){MessageBox.Show("安装已完成，请从此目录打开 Yingzhi.exe\n"+dir+"\n"+Hint(ex));return 2;}
  if(Fallback(null,ex))dir=DefaultPath();
 }finally{if(progress!=null)progress.Dispose();}
 }
 }
}
