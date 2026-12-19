using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("WxReader CatalogFix · WebView2 x86")]
[assembly: AssemblyProduct("WxReader CatalogFix")]
[assembly: AssemblyVersion("2.0.3.0")]
internal static class WxReaderLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "pythonw.exe");
        string app = Path.Combine(root, "app", "windows_webengine.py");
        string option = args.Length == 1 ? args[0] : "";
        if (option != "" && option != "--scheduled" && option != "--smoke-test" &&
            option != "--timer-smoke-test" && option != "--remove-startup" && option != "--plan-check")
            return 2;
        try
        {
            if (!File.Exists(python) || !File.Exists(app))
                throw new FileNotFoundException("请完整解压 WxReader 文件夹后再启动。");
            var start = new ProcessStartInfo(python, "-B \"" + app + "\" " + option) {
                WorkingDirectory = Path.Combine(root,"app"), UseShellExecute = false
            };
            using (var process = Process.Start(start))
            {
                if (process == null) return 1;
                process.WaitForExit();
                return process.ExitCode;
            }
        }
        catch (Exception ex)
        {
            if (option == "") MessageBox.Show(ex.Message, "WxReader", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
