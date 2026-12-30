using System;
using System.IO;
using System.Net;
using System.Text;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Web.WebView2.Core;

[assembly:System.Reflection.AssemblyProduct("映织口播工作台")]
[assembly:System.Reflection.AssemblyFileVersion("1.0.24.0")]
[assembly:System.Reflection.AssemblyDescription("映织口播工作台正式版")]
class Studio : Form {
 const string Home="http://127.0.0.1:18768/";
 const string Title="映织口播工作台";
 string statusFile="launch-"+Process.GetCurrentProcess().Id+".txt";
 Label phase=new Label(),percent=new Label();
 Panel splash=new Panel(),meter=new Panel();
 WebView2 view=new WebView2();
 StatusStrip strip=new StatusStrip();
 ToolStripStatusLabel state=new ToolStripStatusLabel();
 Process child;
 Timer poll=new Timer{Interval=130};
 DateTime start=DateTime.UtcNow;
 bool opening=false;
 string current="正在启动";
 [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")]static extern bool ShowWindow(IntPtr h,int n);
 [DllImport("user32.dll")]static extern bool SetProcessDPIAware();
 [DllImport("shell32.dll")]static extern void SHChangeNotify(int e,uint f,IntPtr a,IntPtr b);
 static void Shortcuts(){
 dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
 foreach(var folder in new[]{Environment.SpecialFolder.DesktopDirectory,Environment.SpecialFolder.Programs}){
 string path=Path.Combine(Environment.GetFolderPath(folder),Title+".lnk");
 dynamic link=shell.CreateShortcut(path);
 link.TargetPath=Application.ExecutablePath;link.WorkingDirectory=Application.StartupPath;
 link.Arguments="";link.IconLocation=Application.ExecutablePath+",0";link.Description=Title;link.Save();
 if(!File.Exists(path))throw new IOException(path);
 }
 SHChangeNotify(0x8000000,0,IntPtr.Zero,IntPtr.Zero);
 }
 [STAThread] static int Main(string[] args){ if(args.Length==2 && args[0]=="/verify"){
 try{
 using(var rsa=new System.Security.Cryptography.RSACryptoServiceProvider()){
 rsa.PersistKeyInCsp=false;
 rsa.FromXmlString(File.ReadAllText(Path.Combine(Application.StartupPath,"public.xml")));
 return rsa.VerifyData(File.ReadAllBytes(Path.Combine(args[1],"app.zip")),"SHA256",File.ReadAllBytes(Path.Combine(args[1],"app.sig")))?0:1;
 }}catch{return 2;}}
 SetProcessDPIAware();
 Application.EnableVisualStyles();Directory.SetCurrentDirectory(Application.StartupPath);
 try{
 if(args.Length>0&&args[0]=="/shortcuts"){Shortcuts();return 0;}
 bool first;
 using(var gate=new System.Threading.Mutex(true,@"Local\YingzhiDesktop105",out first)){
 if(!first){
 foreach(Process p in Process.GetProcessesByName("Yingzhi"))if(p.MainWindowHandle!=IntPtr.Zero){ShowWindow(p.MainWindowHandle,9);SetForegroundWindow(p.MainWindowHandle);break;}
 return 0;}
 Application.Run(new Studio());
 }
 return 0;
 }catch(Exception e){File.WriteAllText("desktop-error.log",e.ToString());MessageBox.Show(e.Message,Title);return 1;}
 }
 Label Caption(string txt,int x,int y,int w,int size,Color col){
 Label l=new Label{Text=txt,Left=x,Top=y,Width=w,Height=46,Font=new Font("Microsoft YaHei UI",size,FontStyle.Regular),ForeColor=col};
 splash.Controls.Add(l);return l;
 }
 Studio(){
 Text=Title;Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
 BackColor=Color.FromArgb(18,53,46);StartPosition=FormStartPosition.CenterScreen;
 ClientSize=new Size(540,245);FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;
 splash.Dock=DockStyle.Fill;Controls.Add(splash);
 Color mint=Color.FromArgb(162,233,194);
 Caption("映织   /   YINGZHI",38,32,460,19,Color.White);
 phase=Caption("正在准备工作台",40,105,405,11,mint);
 percent=Caption("0%",442,105,80,11,mint);
 Panel rail=new Panel{Left=43,Top=148,Width=450,Height=5,BackColor=Color.FromArgb(55,92,81)};
 meter.BackColor=mint;meter.Width=0;meter.Height=5;rail.Controls.Add(meter);splash.Controls.Add(rail);
 Caption("本机版本   "+VersionText(),40,177,455,10,Color.LightGray);
 Shown+=delegate{BeginLaunch();};
 poll.Tick+=delegate{TickLaunch();};
 FormClosed+=delegate{try{File.WriteAllText(statusFile+".closed","");}catch{}};
 }
 string VersionText(){return File.ReadAllText("version").Trim();}
 void BeginLaunch(){
 try{
 if(File.Exists(statusFile))File.Delete(statusFile);
 if(File.Exists(statusFile+".closed"))File.Delete(statusFile+".closed");
 var info=new ProcessStartInfo(@"runtime\python.exe","-E -s -X utf8 boot.py --desktop");
 info.UseShellExecute=false;info.CreateNoWindow=true;
 info.EnvironmentVariables["YINGZHI_STATUS"]=statusFile;
 child=Process.Start(info);poll.Start();
 }catch(Exception e){Fail(e.Message);}
 }
 void Fail(string msg){poll.Stop();MessageBox.Show(this,msg,Title);Close();}
 void TickLaunch(){
 if(opening)return;
 try{
 if(File.Exists(statusFile)){
 string[] s=File.ReadAllText(statusFile).Split('|');
 if(s.Length>=2){
 int n=Int32.Parse(s[0]);phase.Text=s[1];meter.Width=450*n/100;percent.Text=n+"%";
 if(s.Length>2)current=s[2];
 if(n==100){poll.Stop();opening=true;OpenStudio();return;}
 }}
 if(child.HasExited||DateTime.UtcNow.Subtract(start).TotalSeconds>145)Fail("工作台启动失败。请检查安装目录的 error.log 和 server.log。");
 }catch(IOException){}
 }
 async void OpenStudio(){
 try{
 var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Application.StartupPath,"WebView"),null);
 view.Visible=false;view.Dock=DockStyle.Fill;Controls.Add(view);
 await view.EnsureCoreWebView2Async(env);
 var core=view.CoreWebView2;
 core.Settings.AreDefaultContextMenusEnabled=false;core.Settings.AreDevToolsEnabled=false;
 core.Settings.IsStatusBarEnabled=false;core.Settings.IsZoomControlEnabled=false;
 core.NavigationStarting+=(sender,e)=>{if(!e.Uri.StartsWith(Home,StringComparison.Ordinal))e.Cancel=true;};
 core.NewWindowRequested+=(sender,e)=>{e.Handled=true;};
 core.DownloadStarting+=(sender,e)=>{
 using(var d=new SaveFileDialog{FileName=Path.GetFileName(e.ResultFilePath),OverwritePrompt=true}){
 if(d.ShowDialog(this)!=DialogResult.OK)e.Cancel=true;else{e.ResultFilePath=d.FileName;e.Handled=true;}
 }};
 core.NavigationCompleted+=(sender,e)=>{
 if(!e.IsSuccess){Fail("本机服务未就绪，请重新启动。");return;}
 if(!splash.Visible)return;
 splash.Visible=false;FormBorderStyle=FormBorderStyle.Sizable;MaximizeBox=true;
 Rectangle work=Screen.FromControl(this).WorkingArea;
 MinimumSize=new Size(800,570);Size=new Size(Math.Min(1190,work.Width),Math.Min(920,work.Height));CenterToScreen();
 BackColor=Color.FromArgb(244,245,241);view.Visible=true;
 state.Text="  v"+VersionText()+"   ·   "+current;state.Spring=true;state.TextAlign=ContentAlignment.MiddleLeft;
 strip.Items.Add(state);
 var output=new ToolStripStatusLabel("打开作品目录    "){IsLink=true};
 output.Click+=delegate{Process.Start(Directory.CreateDirectory("输出").FullName);};
 strip.Items.Add(output);
 var repair=new ToolStripStatusLabel("恢复桌面图标   "){IsLink=true};
 repair.Click+=delegate{try{Shortcuts();state.Text="桌面和开始菜单快捷方式已恢复";}catch(Exception ex){MessageBox.Show(ex.Message);}};
 strip.Items.Add(repair);strip.SizingGrip=true;Controls.Add(strip);view.BringToFront();
 Text=Title+"   ·   "+VersionText();
 };
 core.Navigate(Home);
 }catch(Exception e){Fail("请确认 Microsoft Edge WebView2 运行时已安装。\n"+e.Message);}
 }
}