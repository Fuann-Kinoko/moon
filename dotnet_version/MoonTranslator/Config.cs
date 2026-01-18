using System;
using System.Collections.Generic;

namespace MoonTranslator
{
    public static class Config
    {
        // ================= 配置区 =================
        public const string PROCESS_NAME = "moon.exe";
        public const string DLL_NAME = "dllmoon.dll";
        public const string INPUT_JSON = "translator/DEV_translation.json";
        public const string FONT_PATH = "translator/NewCinema-ext.ttf";
        public const string SUBT_IMAGES_PATH = "translator/runtime_mods";

        public const int MAX_FONT_SIZE = 0x80000;
        public const int MAX_TEXT_SIZE = 1024 * 1024 * 5; // 5MB Text Buffer
        // =======================================

        public static IntPtr FontBufferPtr;
        public static IntPtr TextBufferPtr;

        public static readonly object DataLock = new object();

        public static int CurrentOffsetThreshold = 999999;

        public static Dictionary<string, int> TextIndex = new Dictionary<string, int>();

        public static List<TranslationEntry> RawEntries = new List<TranslationEntry>();

        public static Dictionary<string, TranslationEntry> KeyMap = new Dictionary<string, TranslationEntry>();

        public const int OFFSET_GW_INSTR = 0x64798;
        public const int OFFSET_SD_INSTR = 0x647A7;

        public static string CurrentSceneName = "init";

        public static bool GodMode = false;
        public static float PlayerSpeedMultiplier = 1.0f;
        public static float TimeScale = 1.0f;

    }
}