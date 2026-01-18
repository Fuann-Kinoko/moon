using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using Microsoft.VisualBasic;
using MoonTranslator;

namespace Doorstop
{
    public class Entrypoint
    {
        private static FileSystemWatcher _watcher;


        public static void Start()
        {
            Log.Info("doorStop拦截成功...");
            var thread = new Thread(RunInjector);
            thread.SetApartmentState(ApartmentState.STA);
            thread.Start();
        }

        private static void RunInjector()
        {
            Log.Info("等待目标 DLL 加载...");
            IntPtr dllHandle = IntPtr.Zero;
            while ((dllHandle = GetModuleHandle(Config.DLL_NAME)) == IntPtr.Zero)
            {
                Thread.Sleep(100);
            }
            Log.Info("找到了");

            Config.FontBufferPtr = Marshal.AllocHGlobal(Config.MAX_FONT_SIZE);
            Config.TextBufferPtr = Marshal.AllocHGlobal(Config.MAX_TEXT_SIZE);

            System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance);
            Compiler.Compile();
            Log.Info("编译成功");

            TextureManager.Init();

            HookCore.Init();
            Log.Info("init hook结束");

            if (!File.Exists(Config.INPUT_JSON))
            {
                Log.Info($"未找到输入文件{Config.INPUT_JSON}，请检查配置");
                return;
            }
            try
            {
                string fullPath = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, Config.INPUT_JSON));
                string dir = Path.GetDirectoryName(fullPath);
                string fileName = Path.GetFileName(fullPath);

                Log.Info($"正在初始化监听器: 目录=[{dir}], 文件=[{fileName}]");

                if (!Directory.Exists(dir))
                {
                    Log.Info($"警告: 目录不存在，跳过监听: {dir}");
                }
                else
                {

                    _watcher = new FileSystemWatcher(dir, fileName);

                    _watcher.NotifyFilter = NotifyFilters.LastWrite | NotifyFilters.CreationTime | NotifyFilters.FileName | NotifyFilters.Size;

                    FileSystemEventHandler handler = (s, e) => {
                        if (e != null && (e.Name.EndsWith(".tmp") || e.Name.StartsWith("~"))) return;

                        Task.Run(() => {
                            try {
                                Thread.Sleep(250);
                                Log.Info($"检测到文件变化 ({e.ChangeType})，开始热重载...");
                                Compiler.Compile();
                                Log.Info("热重载完成");
                            } catch (Exception ex) {
                                Log.Info($"热重载出错: {ex.Message}");
                            }
                        });
                    };

                    _watcher.Changed += handler;
                    _watcher.Created += handler;
                    _watcher.Renamed += (s, e) => handler(s, e); // 重命名也视为变化

                    _watcher.EnableRaisingEvents = true;
                    Log.Info($"文件监听启动成功: {fullPath}");
                    Log.Info("文件监听启动成功");
                }
            }
            catch (Exception ex)
            {
                Log.Info($"文件监听初始化失败: {ex}");
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Log.Info("启动UI");
            Application.Run(new UI());
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Auto)]
        public static extern IntPtr GetModuleHandle(string lpModuleName);
    }
}