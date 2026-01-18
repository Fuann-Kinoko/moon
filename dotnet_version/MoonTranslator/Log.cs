using System;
using System.IO;

namespace MoonTranslator
{
    public static class Log
    {
        private static string LogPath = "moon_hook_debug.txt";

        static Log()
        {
            // try { File.WriteAllText(LogPath, $"--- Session Started {DateTime.Now} ---\n"); } catch {}
        }

        public static void Info(string msg)
        {
            // string line = $"[{DateTime.Now:HH:mm:ss}] {msg}";

            // // 1. 输出到控制台 (黑框)
            // Console.WriteLine(line);

            // // 2. 追加到文件
            // try
            // {
            //     File.AppendAllText(LogPath, line + Environment.NewLine);
            // }
            // catch {}
        }
    }
}