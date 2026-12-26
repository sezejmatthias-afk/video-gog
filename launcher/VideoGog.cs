using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Video Gog")]
[assembly: AssemblyProduct("Video Gog")]
[assembly: AssemblyDescription("Video Gog · 本地短剧工作台")]
[assembly: AssemblyVersion("6.1.0.0")]
[assembly: AssemblyFileVersion("6.1.0.0")]
[assembly: ComVisible(false)]

internal static class VideoGog {
    static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string Python = Path.Combine(Root,@"python\python.exe");
    static readonly string Archive = Path.Combine(Root,@"app\VideoGog.pyz");
    static readonly string Data = Path.GetFullPath(Env("DRAMA_WORKBENCH_DATA", Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"Video Gog\data")));
    static bool quiet = Environment.GetEnvironmentVariable("DRAMA_NO_BROWSER")=="1";
    static string Env(string key,string fallback) {
        string value=Environment.GetEnvironmentVariable(key);
        return String.IsNullOrWhiteSpace(value)?fallback:value;
    }
    static int Fail(string text) {
        if(!quiet) MessageBox.Show(text,"Video Gog",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        return 1;
    }
    static Process Start(string args) {
        var launch = new ProcessStartInfo(Python,"-B -X utf8 \""+Archive+"\" "+args);
        launch.WorkingDirectory=Root;
        launch.UseShellExecute=false;
        launch.CreateNoWindow=true;
        launch.EnvironmentVariables["DRAMA_WORKBENCH_DATA"]=Data;
        launch.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"]="1";
        launch.EnvironmentVariables["PYTHONUTF8"]="1";
        return Process.Start(launch);
    }
    static int Run(string args) {
        using(var child=Start(args)) { child.WaitForExit(); return child.ExitCode; }
    }
    static bool Ready() {
        string bin = Env("VIDEOGOG_MEDIA_DIR",Path.Combine(Env("DRAMA_RUNTIME",Path.Combine(Data,"runtime")),"bin"));
        return File.Exists(Path.Combine(bin,"ffmpeg.exe")) && File.Exists(Path.Combine(bin,"ffprobe.exe"));
    }
    static string ZipArg(string path) {
        if(path.Contains("\"") || !File.Exists(path))throw new IOException("请指定媒体组件 ZIP 文件。");
        return "media \""+Path.GetFullPath(path)+"\"";
    }
    static void Media() {
        using(var box = new Form()) {
            box.Text="Video Gog · 媒体组件";
            box.FormBorderStyle=FormBorderStyle.FixedDialog;
            box.MaximizeBox=false;
            box.StartPosition=FormStartPosition.CenterScreen;
            box.Font=new Font("Microsoft YaHei UI",10);
            box.AutoScaleMode=AutoScaleMode.Dpi;
            box.ClientSize=new Size(554,225);
            var title=new Label {Text="剪辑、审片与视频导出", Left=24,Top=18,Width=506,Height=33,Font=new Font(box.Font,FontStyle.Bold)};
            var info=new Label {Left=24, Top=55, Width=506, Height=101, Text="需要 FFmpeg 和 FFprobe。可从 GitHub 的 GyanD/codexffmpeg 下载约 119 MB 的 9.1 Essentials ZIP，或选择已下载的同名文件。完成后会校验 SHA-256。\n\n跳过后仍能编写剧本和分镜，稍后可从开始菜单补装。"};
            var online=new Button {Text="下载并安装",Left=24,Top=166,Width=150,Height=38};
            var local=new Button {Text="选择离线 ZIP",Left=185,Top=166,Width=156,Height=38};
            var skip=new Button {Text="暂时跳过",Left=396,Top=166,Width=132,Height=38};
            box.Controls.AddRange(new Control[]{title,info,online,local,skip});
            box.CancelButton=skip;
            skip.Click+=(s,e)=>box.Close();
            bool busy=false;
            box.FormClosing+=(s,e)=> {if(busy && e.CloseReason==CloseReason.UserClosing)e.Cancel=true;};
            Action<string> begin=delegate(string args) {
                var child=Start(args);
                busy=true;
                online.Enabled=local.Enabled=skip.Enabled=false;
                info.Text="正在准备并校验媒体组件，请稍候。下载速度取决于网络。\n只安装媒体工具，不下载 AI 模型。";
                var timer=new System.Windows.Forms.Timer {Interval=300};
                timer.Tick+=(s,e)=>{
                    if(!child.HasExited)return;
                    timer.Stop();timer.Dispose();
                    bool ok=child.ExitCode==0 && Ready();
                    child.Dispose();
                    busy=false;
                    if(ok)box.Close();
                    else {
                        info.Text="未能安装。请检查网络和剩余空间，或选择 GyanD 9.1 的 ffmpeg-9.1-essentials_build.zip 原始压缩包。已有其他组件时，请检查 VIDEOGOG_MEDIA_DIR 和 DRAMA_RUNTIME。";
                        online.Enabled=local.Enabled=skip.Enabled=true;
                    }
                };
                timer.Start();
            };
            online.Click+=(s,e)=>begin("media --download");
            local.Click+=(s,e)=>{
                using(var chooser=new OpenFileDialog {Filter="FFmpeg 9.1 Essentials ZIP|*.zip",Title="选择 ffmpeg-9.1-essentials_build.zip"}) {
                    if(chooser.ShowDialog(box)==DialogResult.OK)begin(ZipArg(chooser.FileName));
                }
            };
            box.ShowDialog();
        }
    }
    [STAThread]
    static int Main(string[] args) {
        try {
            Application.EnableVisualStyles();
            if(!File.Exists(Python)||!File.Exists(Archive)||!File.Exists(Path.Combine(Root,@"app\web\index.html")))
                return Fail("找不到完整的工作台。请重新安装 Video Gog。");
            Directory.CreateDirectory(Data);
            if(args.Length==2 && args[0]=="--media-zip")return Run(ZipArg(args[1]));
            bool mediaOnly=(args.Length==1 && args[0]=="--media");
            bool stop=(args.Length==1 && args[0]=="--stop");
            if(args.Length>1 || (args.Length==1 && !mediaOnly && !stop && args[0]!="--no-browser" && args[0]!="--browser"))
                return Fail("请从开始菜单启动 Video Gog。");
            if(args.Length==1 && args[0]=="--no-browser")quiet=true;
            int port;
            if(!int.TryParse(Env("DRAMA_PORT","8786"),out port)||port<1||port>65535)return Fail("工作台端口设置不正确。");
            if(stop) {
                int ret=Run("launch --stop");
                return ret==0?0:Fail("未停止服务。请核对本机端口，并等待正在运行的任务结束。");
            }
            bool owner;
            using(var guard=new Mutex(true,@"Local\VideoGog_Desktop_"+port.ToString(),out owner)) {
                if(!owner)return 0;
                try {
                    string prompted=Path.Combine(Data,"media-prompted");
                    if(!quiet && !Ready() && (mediaOnly || !File.Exists(prompted))) {
                        Media();
                        if(!Ready())File.WriteAllText(prompted,"skipped");
                    }
                    if(mediaOnly) {
                        if(!quiet && Ready())MessageBox.Show("FFmpeg 和 FFprobe 已就绪。","Video Gog");
                        return Ready()?0:1;
                    }
                    int result=Run("launch "+String.Join(" ",args));
                    return result==0?0:Fail("未能启动工作台。请检查端口是否被其他版本占用。日志位于\n"+Path.Combine(Data,"server.log"));
                } finally { guard.ReleaseMutex(); }
            }
        } catch(Exception ex) { return Fail("启动 Video Gog 时遇到问题。\n"+ex.Message); }
    }
}
