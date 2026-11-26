using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("WxReader 2.0.2 目录修复版")]
[assembly: AssemblyProduct("WxReader")]
[assembly: AssemblyVersion("2.0.2.1")]
internal static class WxReaderLauncher
{
    [STAThread]
    private static int Main()
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "pythonw.exe");
        string app = Path.Combine(root, "app", "Application.py");
        try
        {
            if (!File.Exists(python) || !File.Exists(app))
                throw new FileNotFoundException("请将修复版整个文件夹解压到同一位置，再启动 WxReader。");
            var start = new ProcessStartInfo(python, "\"" + app + "\"") {
                WorkingDirectory = Path.Combine(root, "app"), UseShellExecute = false
            };
            using (var process = Process.Start(start)) { return process == null ? 1 : 0; }
        }
        catch (Exception ex)
        {
            MessageBox.Show(ex.Message, "WxReader", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
