using System;
using System.IO;
using System.Drawing;
using System.Drawing.Drawing2D;
class IconBuild{
 static void Main(){
 using(var stream=File.Create("Yingzhi.ico"))
 using(var w=new BinaryWriter(stream)){
 int[] sizes={16,24,32,48,64,128,256};
 w.Write((short)0);w.Write((short)1);w.Write((short)sizes.Length);
 int offset=6+16*sizes.Length;
 foreach(var n in sizes){
 using(var image=new Bitmap(n,n))
 using(var g=Graphics.FromImage(image))
 using(var buf=new MemoryStream()){
 g.SmoothingMode=SmoothingMode.AntiAlias;g.ScaleTransform(n/40f,n/40f);
 var path=new GraphicsPath();
 for(int i=0;i<4;i++)path.AddArc(i==0||i==3?0:20,i<2?0:20,20,20,180+i*90,90);
 path.CloseFigure();g.FillPath(new SolidBrush(Color.FromArgb(17,87,65)),path);
 using(var pen=new Pen(Color.FromArgb(195,241,206),3.5f)){
 pen.LineJoin=LineJoin.Round;pen.StartCap=pen.EndCap=LineCap.Round;
 g.DrawLines(pen,new[]{new Point(10,10),new Point(26,20),new Point(10,30),new Point(10,10)});
 g.DrawLines(pen,new[]{new Point(20,10),new Point(35,20),new Point(20,30)});
 }
 image.Save(buf,System.Drawing.Imaging.ImageFormat.Png);
 w.Write((byte)n);w.Write((byte)n);w.Write((short)0);w.Write((short)1);w.Write((short)32);w.Write((int)buf.Length);w.Write(offset);
 long pos=stream.Position;stream.Position=offset;w.Write(buf.ToArray());offset+=(int)buf.Length;stream.Position=pos;
 }}}
 }}