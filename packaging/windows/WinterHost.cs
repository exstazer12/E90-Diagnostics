// x86 WebView2 child surface. Commands travel only via inherited pipes.
using System;
using System.IO;
using System.Text;
using System.Threading;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

sealed class WinterHost : Form {
    [DllImport("user32.dll")] static extern IntPtr SetParent(IntPtr child, IntPtr parent);
    [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr hwnd,int index,int value);
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr hwnd,int index);
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr hwnd,out Rect rect);
    [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr child);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [StructLayout(LayoutKind.Sequential)] struct Rect {public int left,top,right,bottom;}
    readonly WebView2 web=new WebView2();
    readonly IntPtr parent;
    readonly string page;
    readonly System.Windows.Forms.Timer resize=new System.Windows.Forms.Timer();
    WinterHost(string[] args) {
        parent=new IntPtr(long.Parse(args[0]));
        page=new Uri(Path.GetFullPath(args[1])).AbsoluteUri;
        FormBorderStyle=FormBorderStyle.None;
        ShowInTaskbar=false;
        StartPosition=FormStartPosition.Manual;
        Left=-20000;
        web.Dock=DockStyle.Fill;
        Controls.Add(web);
        Shown+=Setup;
    }
    void Fit(object sender,EventArgs e) {
        Rect r;
        if(!GetClientRect(parent,out r)){Close();return;}
        SetBounds(0,0,r.right,r.bottom);
    }
    async void Setup(object sender,EventArgs e) {
        try {
            SetWindowLong(Handle,-16,(GetWindowLong(Handle,-16)&0x7fffffff)|0x40000000);
            SetParent(Handle,parent);
            if(GetParent(Handle)!=parent)throw new InvalidOperationException("Parent");
            resize.Interval=80;
            resize.Tick+=Fit;
            resize.Start();
            Fit(null,null);
            var data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"E90 Diagnostics","WebView2");
            var env=await CoreWebView2Environment.CreateAsync(null,data);
            await web.EnsureCoreWebView2Async(env);
            var core=web.CoreWebView2;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.Settings.AreHostObjectsAllowed=false;
            core.Settings.IsStatusBarEnabled=false;
            core.NewWindowRequested+=(s,x)=>x.Handled=true;
            core.NavigationStarting+=(s,x)=>x.Cancel=!Same(x.Uri);
            core.WebMessageReceived+=async (s,x)=>{
                if(Same(x.Source) && Environment.GetEnvironmentVariable("RUNNER_TEMP")!=null && x.TryGetWebMessageAsString()=="[\"page\",0]" && Environment.GetEnvironmentVariable("E90_SMOKE")=="1"){
                    await System.Threading.Tasks.Task.Delay(1000);
                    using(var file=File.Create(Path.Combine(Environment.GetEnvironmentVariable("RUNNER_TEMP"),"E90-windows.png")))
                        await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,file);
                }
                if(Same(x.Source))Console.WriteLine(x.TryGetWebMessageAsString());
            };
            core.NavigationCompleted+=(s,x)=>{if(!x.IsSuccess)Close();};
            core.ProcessFailed+=(s,x)=>{if(x.ProcessFailedKind==CoreWebView2ProcessFailedKind.BrowserProcessExited)Close();};
            core.Navigate(page);
            var thread=new Thread(ReadPipe);
            thread.IsBackground=true;
            thread.Start();
        }catch(Exception ex){Console.Error.WriteLine(ex);Close();}
    }
    bool Same(string url){return string.Equals(new Uri(url).AbsoluteUri,page,StringComparison.OrdinalIgnoreCase);}
    void ReadPipe(){
        try{
            string line;
            while((line=Console.ReadLine())!=null){
                string script=line;
                BeginInvoke(new Action(()=>{if(!IsDisposed && Same(web.Source.AbsoluteUri))web.ExecuteScriptAsync(script);}));
            }
            BeginInvoke(new Action(Close));
        }catch(InvalidOperationException){}
    }
    [STAThread] static void Main(string[] args) {
        if(args.Length!=2)return;
        Console.InputEncoding=new UTF8Encoding(false);
        Console.OutputEncoding=new UTF8Encoding(false);
        SetProcessDPIAware();
        Application.EnableVisualStyles();
        Application.Run(new WinterHost(args));
    }
}
