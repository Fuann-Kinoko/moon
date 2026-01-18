using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Text;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using Newtonsoft.Json;
using Doorstop;
using System.Reflection;

namespace MoonTranslator
{
    public static class Compiler
    {
        private static byte[] GetEmbeddedFontBytes(string resourceName)
        {
            var assembly = Assembly.GetExecutingAssembly();

            foreach(var name in assembly.GetManifestResourceNames()) Log.Info("Res: " + name);
            using (Stream stream = assembly.GetManifestResourceStream(resourceName))
            {
                if (stream == null) return null;

                byte[] buffer = new byte[stream.Length];
                stream.Read(buffer, 0, buffer.Length);
                return buffer;
            }
        }


        // 计算游戏特殊的 SJIS 到 Offset 的映射
        public static int GameSjisToOffset(int sjis)
        {
            int h = (sjis >> 8) & 0xFF;
            int l = sjis & 0xFF;
            int v4 = (h < 0xE0) ? (h - 0x81) : (h - 0xC1);
            int v5 = v4 * 2;
            int n_1 = (l >= 0x80 && l <= 0x9E) ? (l - 1) : l;
            int v3 = (n_1 < 0x9E) ? (n_1 - 0x1F) : (n_1 - 0x7E);
            int v6 = (n_1 < 0x9E) ? 0 : 1;
            return 3072 * (v6 | v5) + 32 * (v3 - 33);
        }

        private static bool IsKanaOrAscii(char c)
        {
            int code = c;
            return code <= 0x7F || (0x3040 <= code && code <= 0x30FF) || (0xFF61 <= code && code <= 0xFF9F) || (0x3000 <= code && code <= 0x303F);
        }

        private static IEnumerable<(int Code, char Char)> YieldRealSjisChars()
        {
            var ranges = new List<(int, int)> { (0x889F, 0x9872), (0x989F, 0x9FFC), (0xE040, 0xEAA4) };
            Encoding sjis = Encoding.GetEncoding(932, EncoderFallback.ExceptionFallback, DecoderFallback.ExceptionFallback);

            foreach (var (start, end) in ranges)
            {
                for (int code = start; code <= end; code++)
                {
                    int h = (code >> 8) & 0xFF;
                    int l = code & 0xFF;

                    if (l == 0x7F || (0x80 <= l && l <= 0x9F)) continue;
                    if (h == 0x8F && !((0x40 <= l && l <= 0x7E) || (0x80 <= l && l <= 0xFC))) continue;

                    byte[] bytes = { (byte)h, (byte)l };
                    char ch;
                    try
                    {
                        ch = sjis.GetString(bytes)[0];
                    }
                    catch (DecoderFallbackException)
                    {
                        continue;
                    }
                    yield return (code, ch);
                }
            }
        }

        public static void Compile()
        {
            lock (Config.DataLock)
            {
                try
                {
                    if (!File.Exists(Config.INPUT_JSON)) return;

                    string jsonContent = "";
                    for (int i = 0; i < 5; i++)
                    {
                        try
                        {
                            using (var fs = new FileStream(Config.INPUT_JSON, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                            using (var sr = new StreamReader(fs, Encoding.UTF8))
                            {
                                jsonContent = sr.ReadToEnd();
                            }
                            break;
                        }
                        catch (IOException)
                        {
                            System.Threading.Thread.Sleep(50);
                        }
                    }

                    if (string.IsNullOrEmpty(jsonContent))
                    {
                        return;
                    }

                    var entries = JsonConvert.DeserializeObject<List<TranslationEntry>>(jsonContent);
                    if (entries == null) return;

                    Config.RawEntries = entries;

                    HashSet<char> charset = new HashSet<char>();
                    foreach (var entry in entries)
                    {
                        string content = !string.IsNullOrEmpty(entry.Translation) ? entry.Translation : entry.Text;
                        if (string.IsNullOrEmpty(content)) continue;

                        foreach (char c in content)
                        {
                            if (!IsKanaOrAscii(c) && !"[]npigmelvut".Contains(c))
                                charset.Add(c);
                        }
                    }
                    var sortedChars = charset.OrderBy(c => c).ToList();

                    byte[] fontBlob = new byte[Config.MAX_FONT_SIZE];
                    Dictionary<char, char> charToProxy = new Dictionary<char, char>();
                    int firstOffset = -1;

                    using (PrivateFontCollection pfc = new PrivateFontCollection())
                    {
                        Font font;
                        IntPtr fontPtr = IntPtr.Zero;
                        try
                        {
                            string resourceName = "MoonTranslator.Font.ttf";
                            byte[] fontData = GetEmbeddedFontBytes(resourceName);
                            if (fontData != null)
                            {
                                fontPtr = Marshal.AllocCoTaskMem(fontData.Length);
                                Marshal.Copy(fontData, 0, fontPtr, fontData.Length);
                                pfc.AddMemoryFont(fontPtr, fontData.Length);
                                font = new Font(pfc.Families[0], 16, GraphicsUnit.Pixel);
                            }
                            else
                            {
                                // var names = string.Join(", ", Assembly.GetExecutingAssembly().GetManifestResourceNames());
                                // Log.Info($"Resource not found! Available: {names}");

                                Log.Info($"[Compiler] Embedded font '{resourceName}' not found!");
                                font = new Font("MS Gothic", 16, GraphicsUnit.Pixel);
                            }
                        }
                        catch (Exception ex)
                        {
                            Log.Info($"[Compiler] Font Error: {ex.Message}");
                            font = new Font("MS Gothic", 16, GraphicsUnit.Pixel);
                        }

                        using (font)
                        using (Bitmap bmp = new Bitmap(16, 16))
                        using (Graphics g = Graphics.FromImage(bmp))
                        {
                            g.TextRenderingHint = TextRenderingHint.SingleBitPerPixelGridFit;
                            g.PageUnit = GraphicsUnit.Pixel;

                            var codeGen = YieldRealSjisChars().GetEnumerator();

                            foreach (char chChinese in sortedChars)
                            {
                                if (!codeGen.MoveNext())
                                {
                                    Log.Info("[Compiler] Warning: SJIS space exhausted!");
                                    break;
                                }

                                int sjisCode = codeGen.Current.Code;
                                char chProxy = codeGen.Current.Char;
                                charToProxy[chChinese] = chProxy;

                                g.Clear(Color.Black);
                                g.DrawString(chChinese.ToString(), font, Brushes.White, -4, -4);

                                int offset = GameSjisToOffset(sjisCode);
                                if (firstOffset == -1) firstOffset = offset;

                                if (offset + 32 > fontBlob.Length)
                                {
                                    Log.Info($"[Compiler] Error: Font buffer overflow at char {chChinese}");
                                    continue;
                                }

                                for (int y = 0; y < 16; y++)
                                {
                                    int b0 = 0, b1 = 0;
                                    for (int x = 0; x < 8; x++)
                                    {
                                        if (bmp.GetPixel(x, y).R > 128) b0 |= (1 << (7 - x));
                                        if (bmp.GetPixel(x + 8, y).R > 128) b1 |= (1 << (7 - x));
                                    }
                                    fontBlob[offset + y * 2] = (byte)b0;
                                    fontBlob[offset + y * 2 + 1] = (byte)b1;
                                }
                            }
                            codeGen.Dispose();
                        }

                        if (fontPtr != IntPtr.Zero)
                        {
                            Marshal.FreeCoTaskMem(fontPtr);
                            fontPtr = IntPtr.Zero;
                        }
                    }

                    List<byte> textBlob = new List<byte>();
                    Dictionary<string, int> newIndex = new Dictionary<string, int>();
                    Dictionary<string, TranslationEntry> newKeyMap = new Dictionary<string, TranslationEntry>();
                    Dictionary<(string, string), int> variantCounters = new Dictionary<(string, string), int>();

                    foreach (var entry in entries)
                    {
                        string content = !string.IsNullOrEmpty(entry.Translation) ? entry.Translation : entry.Text;
                        if (content == null) content = "";

                        StringBuilder finalStr = new StringBuilder();

                        for (int i = 0; i < content.Length; i++)
                        {
                            char c = content[i];
                            if (c == '[')
                            {
                                int end = content.IndexOf(']', i);
                                if (end != -1)
                                {
                                    finalStr.Append(content.Substring(i, end - i + 1));
                                    i = end;
                                    continue;
                                }
                            }
                            finalStr.Append(charToProxy.ContainsKey(c) ? charToProxy[c] : c);
                        }

                        int currentOffset = textBlob.Count;
                        byte[] bytes = Encoding.UTF8.GetBytes(finalStr.ToString());
                        textBlob.AddRange(bytes);
                        textBlob.Add(0);

                        string f = entry.File ?? "";
                        string l = entry.Label ?? "";
                        var combo = (f, l);

                        if (!variantCounters.ContainsKey(combo)) variantCounters[combo] = 0;
                        int vIdx = variantCounters[combo]++;

                        string key1 = $"{f}|{l}|{vIdx}";
                        newIndex[key1] = currentOffset;
                        newKeyMap[key1] = entry;

                        if (vIdx == 0)
                        {
                            string key2 = $"{f}|{l}";
                            newIndex[key2] = currentOffset;
                            newKeyMap[key2] = entry;
                        }
                        if (!string.IsNullOrEmpty(entry.Id))
                        {
                            string key3 = $"{f}|{entry.Id}";
                            newIndex[key3] = currentOffset;
                            newKeyMap[key3] = entry;
                        }
                    }

                    lock (Config.TextIndex)
                    {
                        Config.CurrentOffsetThreshold = firstOffset == -1 ? 999999 : firstOffset;

                        if (fontBlob.Length <= Config.MAX_FONT_SIZE)
                        {
                            Marshal.Copy(fontBlob, 0, Config.FontBufferPtr, fontBlob.Length);
                        }
                        else
                        {
                            Log.Info($"[Compiler] Font blob too large! ({fontBlob.Length} > {Config.MAX_FONT_SIZE})");
                        }

                        if (textBlob.Count <= Config.MAX_TEXT_SIZE)
                        {
                            Marshal.Copy(textBlob.ToArray(), 0, Config.TextBufferPtr, textBlob.Count);
                        }
                        else
                        {
                            Log.Info($"[Compiler] Text blob too large! ({textBlob.Count} > {Config.MAX_TEXT_SIZE})");
                        }

                        Config.TextIndex = newIndex;
                        Config.KeyMap = newKeyMap;
                    }

                    // Log.Info($"[Compiler] Reloaded {entries.Count} entries.");
                }
                catch (Exception e)
                {
                    Log.Info($"[Compiler] ERROR: {e.GetType().Name} - {e.Message}");
                    Log.Info(e.StackTrace);
                }
            }
        }
    }
}