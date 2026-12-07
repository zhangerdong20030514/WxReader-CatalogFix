using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("WxReader CatalogFix")]
[assembly: AssemblyProduct("WxReader")]
[assembly: AssemblyVersion("2.0.2.3")]
internal static class WxReaderLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "pythonw.exe");
        string app = Path.Combine(root, "app", "Application.py");
        try
        {
            if (!File.Exists(python) || !File.Exists(app))
                throw new FileNotFoundException("请将修复版整个文件夹解压到同一位置，再启动 WxReader。");
            bool smoke = args.Length == 1 && args[0] == "--smoke-test";
            var start = new ProcessStartInfo(python, "\"" + app + "\"" + (smoke ? " --smoke-test" : "")) {
                WorkingDirectory = Path.Combine(root, "app"), UseShellExecute = false
            };
            using (var process = Process.Start(start))
            {
                if (process == null) return 1;
                if (!smoke) return 0;
                process.WaitForExit();
                return process.ExitCode;
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "WxReader", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
