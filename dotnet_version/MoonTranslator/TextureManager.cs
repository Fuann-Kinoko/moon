using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;

namespace MoonTranslator
{
    public static class TextureManager
    {
        public static Dictionary<ulong, byte[]> Replacements = new Dictionary<ulong, byte[]>();

        // 场景过滤列表
        public static HashSet<string> TargetScenes = new HashSet<string> { "maou", "load" };

        public static void Init()
        {
            try
            {
                LoadMods();
            }
            catch (Exception ex)
            {
                Log.Info($"[Texture] Load Failed: {ex.Message}");
            }
        }

        public static void LoadMods()
        {
            Replacements.Clear();
            string modDir = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, Config.SUBT_IMAGES_PATH));
            Log.Info($"[Texture] Loading mods from [{modDir}]...");
            Log.Info($"是否存在：{Directory.Exists(modDir)}");
            if (!Directory.Exists(modDir)) return;

            var pngFiles = Directory.GetFiles(modDir, "*.png", SearchOption.AllDirectories);
            Log.Info($"[Texture] Found {pngFiles.Length} png files.");

            foreach (var pngPath in pngFiles)
            {
                try
                {
                    string dir = Path.GetDirectoryName(pngPath);
                    string fileName = Path.GetFileNameWithoutExtension(pngPath);
                    var parts = fileName.Split('_');
                    if (parts.Length < 3) continue;

                    string scene = parts[0];
                    string rawName = $"{scene}_{parts[1]}.bin";
                    string clutName = $"{scene}_{parts[2]}.bin";

                    string rawPath = Path.Combine(dir, rawName);
                    string clutPath = Path.Combine(dir, clutName);

                    if (File.Exists(rawPath) && File.Exists(clutPath))
                    {
                        byte[] rawBytes = File.ReadAllBytes(rawPath);
                        ulong hash = ComputeHashBytes(rawBytes);

                        byte[] packedData = PackImage(pngPath, clutPath);
                        if (packedData != null)
                        {
                            Replacements[hash] = packedData;
                            Log.Info($"[Texture] Loaded: {fileName} (Hash: {hash:X})");
                        }
                    }
                }
                catch (Exception e)
                {
                    Log.Info($"[Texture] Error processing {pngPath}: {e.Message}");
                }
            }
        }


        // FNV-1a 64-bit Hash
        public static unsafe ulong ComputeHash(IntPtr ptr, int length)
        {
            ulong hash = 14695981039346656037; // FNV_offset_basis
            byte* p = (byte*)ptr;
            for (int i = 0; i < length; i++)
            {
                hash ^= p[i];
                hash *= 1099511628211; // FNV_prime
            }
            return hash;
        }

        public static ulong ComputeHashBytes(byte[] data)
        {
            ulong hash = 14695981039346656037;
            for (int i = 0; i < data.Length; i++)
            {
                hash ^= data[i];
                hash *= 1099511628211;
            }
            return hash;
        }

        private static List<Color> LoadClut(string clutPath)
        {
            byte[] data = File.ReadAllBytes(clutPath);
            List<Color> palette = new List<Color>();
            for (int i = 0; i < data.Length; i += 2)
            {
                ushort val = BitConverter.ToUInt16(data, i);
                int r = (val & 0x1F) << 3;
                int g = ((val >> 5) & 0x1F) << 3;
                int b = ((val >> 10) & 0x1F) << 3;
                palette.Add(Color.FromArgb(255, r, g, b));
            }
            return palette;
        }

        private static int GetClosestColorIndex(Color target, List<Color> palette, int maxColors)
        {
            // 透明处理 (简单的 alpha 阈值)
            if (target.A < 128) return 0;

            int bestIdx = 0;
            double minDist = double.MaxValue;

            int limit = Math.Min(palette.Count, maxColors);

            for (int i = 0; i < limit; i++)
            {
                Color c = palette[i];
                double dist = Math.Pow(target.R - c.R, 2) + Math.Pow(target.G - c.G, 2) + Math.Pow(target.B - c.B, 2);
                if (dist < minDist)
                {
                    minDist = dist;
                    bestIdx = i;
                    if (dist == 0) break;
                }
            }
            return bestIdx;
        }

        private static byte[] PackImage(string imgPath, string clutPath)
        {
            using (Bitmap bmp = new Bitmap(imgPath))
            {
                List<Color> palette = LoadClut(clutPath);
                bool is8bpp = palette.Count > 16;

                List<byte> indices = new List<byte>();
                int maxSearch = is8bpp ? palette.Count : 16;

                BitmapData bmpData = bmp.LockBits(new Rectangle(0, 0, bmp.Width, bmp.Height), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);

                unsafe
                {
                    byte* ptr = (byte*)bmpData.Scan0;
                    int bytesPerPixel = 4;

                    for (int y = 0; y < bmp.Height; y++)
                    {
                        byte* row = ptr + (y * bmpData.Stride);
                        for (int x = 0; x < bmp.Width; x++)
                        {
                            byte b = row[x * bytesPerPixel];
                            byte g = row[x * bytesPerPixel + 1];
                            byte r = row[x * bytesPerPixel + 2];
                            byte a = row[x * bytesPerPixel + 3];

                            Color c = Color.FromArgb(a, r, g, b);
                            int idx = GetClosestColorIndex(c, palette, maxSearch);
                            indices.Add((byte)idx);
                        }
                    }
                }
                bmp.UnlockBits(bmpData);

                if (is8bpp)
                {
                    return indices.ToArray();
                }
                else
                {
                    // 4bpp Packing
                    byte[] packed = new byte[indices.Count / 2];
                    for (int i = 0; i < indices.Count; i += 2)
                    {
                        byte p0 = (byte)(indices[i] & 0x0F);
                        byte p1 = (i + 1 < indices.Count) ? (byte)(indices[i + 1] & 0x0F) : (byte)0;
                        packed[i / 2] = (byte)((p1 << 4) | p0);
                    }
                    return packed;
                }
            }
        }
    }
}