// WebView2 UI-thread adapter for the x86 PySide2 front end.
// No host objects or arbitrary native method calls are exposed to page scripts.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;

namespace WxReader {
    public sealed class EdgeHost : IDisposable {
        private readonly Queue<string> events = new Queue<string>();
        private CoreWebView2Controller controller;
        private CoreWebView2 web;
        private string origin;
        private bool closed, visible;
        private int width, height;
        private string address;
        private string shortcuts = "";
        private ulong nav;
        private void Emit(string message) {
            if (!closed) events.Enqueue(message);
        }
        public string NextEvent() {
            return events.Count == 0 ? null : events.Dequeue();
        }
        static EdgeHost() {
            CoreWebView2Environment.SetLoaderDllFolderPath(Path.GetDirectoryName(typeof(EdgeHost).Assembly.Location));
        }
        public static string Version() {
            return CoreWebView2Environment.GetAvailableBrowserVersionString(null);
        }
        private bool Trusted(string address) {
            Uri target;
            return Uri.TryCreate(address, UriKind.Absolute, out target) &&
                target.GetLeftPart(UriPartial.Authority) == origin && target.UserInfo.Length == 0;
        }
        public async void Start(IntPtr hwnd, string folder, string allowedOrigin, string script) {
            origin = allowedOrigin;
            try {
                if (Thread.CurrentThread.GetApartmentState() != ApartmentState.STA)
                    throw new InvalidOperationException("WebView2 requires a UI thread.");
                if (!(SynchronizationContext.Current is WindowsFormsSynchronizationContext))
                    SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
                var env = await CoreWebView2Environment.CreateAsync(null, folder, null);
                if (closed) return;
                var c = await env.CreateCoreWebView2ControllerAsync(hwnd);
                if (closed) { c.Close(); return; }
                controller = c;
                controller.Bounds = new Rectangle(0, 0, width, height);
                controller.IsVisible = visible;
                var page = controller.CoreWebView2;
                page.Settings.AreHostObjectsAllowed = false;
                page.Settings.IsPasswordAutosaveEnabled = false;
                page.Settings.IsGeneralAutofillEnabled = false;
                page.Settings.IsStatusBarEnabled = false;
                controller.AcceleratorKeyPressed += Accelerate;
                page.NavigationStarting += (sender,args) => {
                    nav = args.NavigationId;
                    Emit("start:" + args.Uri);
                };
                page.SourceChanged += (sender,args) => Emit("url:" + page.Source);
                page.DocumentTitleChanged += (sender,args) => Emit("title:" + page.DocumentTitle);
                page.NavigationCompleted += (sender,args) => {
                    if (nav == args.NavigationId) Emit("loaded:" + (args.IsSuccess ? "1" : "0"));
                };
                page.ProcessFailed += (sender,args) => Emit("error:" + args.ProcessFailedKind.ToString());
                page.NewWindowRequested += (sender,args) => {
                    args.Handled = true;
                    if (args.IsUserInitiated && !String.IsNullOrEmpty(args.Uri) &&
                        args.Uri.StartsWith("https://", StringComparison.OrdinalIgnoreCase)) page.Navigate(args.Uri);
                };
                page.WebMessageReceived += (sender,args) => {
                    if (!Trusted(args.Source) || !Trusted(page.Source)) return;
                    try {
                        string message = args.TryGetWebMessageAsString();
                        if (message != null && message.Length <= 4194304 && events.Count < 256)
                            Emit("msg:" + message);
                    } catch (ArgumentException) {} catch (InvalidOperationException) {}
                };
                await page.AddScriptToExecuteOnDocumentCreatedAsync(script);
                if (closed) return;
                web = page;
                if (!String.IsNullOrEmpty(address)) web.Navigate(address);
            } catch (Exception ex) { Emit("error:" + ex.Message); }
        }

        public void SetShortcuts(string list) { shortcuts = "|" + list + "|"; }
        private void Accelerate(object sender, CoreWebView2AcceleratorKeyPressedEventArgs e) {
            int key = (int)e.VirtualKey;
            Keys mods = Control.ModifierKeys;
            string s = "";
            if (mods == Keys.None && key >= 112 && key <= 123) s = "F" + (key - 111);
            if (mods == Keys.None && key == 187) s = "=";
            if (mods == Keys.None && key == 189) s = "-";
            if (mods == Keys.Alt && key == 81) s = "Alt+Q";
            if (s.Length == 0 || !shortcuts.Contains("|" + s + "|")) return;
            e.Handled = true;
            if (e.PhysicalKeyStatus.WasKeyDown == 0 &&
                (e.KeyEventKind == CoreWebView2KeyEventKind.KeyDown ||
                 e.KeyEventKind == CoreWebView2KeyEventKind.SystemKeyDown)) Emit("key:" + s);
        }
        public void SetBounds(int w, int h, bool show) {
            if (w > 1 && h > 1) { width = w; height = h; }
            visible = show;
            if (controller == null || closed) return;
            controller.Bounds = new Rectangle(0, 0, width, height);
            controller.IsVisible = show;
            controller.NotifyParentWindowPositionChanged();
        }
        public void Go(string url) {
            address = url;
            if (!closed && web != null) web.Navigate(url);
        }
        public void Reload() { if (!closed && web != null) web.Reload(); }
        public async void Execute(int id, string script) {
            string result = "null";
            try {
                if (web != null && !closed && Trusted(web.Source))
                    result = await web.ExecuteScriptAsync(script);
            } catch (Exception) {
                // A navigation or close can invalidate outstanding JS callbacks.
            }
            if (id > 0) Emit("js:" + id + ":" + result);
        }
        public void Dispose() {
            if (closed) return;
            closed = true;
            events.Clear();
            if (controller != null) controller.Close();
            web = null;
            controller = null;
        }
    }
}
