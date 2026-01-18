using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using MinHook;

namespace MoonTranslator
{
    public static class HookCore
    {
        private static HookEngine _engine;
        private static IntPtr _dllBase; // 保存基址
        private static IntPtr _ptrGameWork;
        private static IntPtr _ptrSubmapData;

        private static float _timeAccumulator = 0.0f;


        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate IntPtr FontDelegate(int m);

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate IntPtr MsgLabelDelegate(IntPtr p1, IntPtr file, IntPtr label);

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate IntPtr Msg3ParamDelegate(IntPtr p1, IntPtr file, IntPtr label, int p3);

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate IntPtr MsgByNoDelegate(IntPtr file, int id);
        // 纹理加载
        // int type, int unknown, int size, IntPtr dataPtr
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void LoadTextureDelegate(int type, IntPtr locInfo, int size, IntPtr dataPtr, int unknownType);
        // 检查时间/状态函数
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate long CheckTimeDelegate();
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void SetPlayerSpeedDelegate(int course, int speedX, int speedY);


        // 原始函数保存处
        private static FontDelegate _fontOrig;
        private static MsgLabelDelegate _msgLabelOrig;
        private static Msg3ParamDelegate _msg3ParamOrig;
        private static MsgByNoDelegate _msgByNoOrig;
        private static LoadTextureDelegate _loadTextureOrig;
        private static CheckTimeDelegate _checkTimeOrig;
        private static SetPlayerSpeedDelegate _setPlayerSpeedOrig;




        public static void Init()
        {
            _engine = new HookEngine();

            _dllBase = IntPtr.Zero;
            using (var process = Process.GetCurrentProcess())
            {
                foreach (ProcessModule module in process.Modules)
                {
                    if (module.ModuleName.ToLower() == Config.DLL_NAME)
                    {
                        _dllBase = module.BaseAddress;
                        break;
                    }
                }
            }

            if (_dllBase == IntPtr.Zero) {
                Log.Info($"DLL {Config.DLL_NAME} not found");
                return;
            }
            Log.Info($"DLL {Config.DLL_NAME} found at {_dllBase.ToInt64():X}");

            _fontOrig = _engine.CreateHook<FontDelegate>(_dllBase + 0x6AB50, DetourFont);
            _msgLabelOrig = _engine.CreateHook<MsgLabelDelegate>(_dllBase + 0x1EB0, DetourMsgLabel);
            _msg3ParamOrig = _engine.CreateHook<Msg3ParamDelegate>(_dllBase + 0x1DD0, DetourMsg3Param);
            _msgByNoOrig = _engine.CreateHook<MsgByNoDelegate>(_dllBase + 0x21F0, DetourMsgByNo);
            _loadTextureOrig = _engine.CreateHook<LoadTextureDelegate>(_dllBase + 0x4310, DetourLoadTexture);
            _checkTimeOrig = _engine.CreateHook<CheckTimeDelegate>(_dllBase + 0x6DC40, DetourCheckTime);
            _setPlayerSpeedOrig = _engine.CreateHook<SetPlayerSpeedDelegate>(_dllBase + 0x7C620, DetourSetPlayerSpeed);


            var instrGw = _dllBase + Config.OFFSET_GW_INSTR;
            var dispGw = Marshal.ReadInt32(instrGw + 3);
            _ptrGameWork = instrGw + 7 + dispGw;

            var instrSd = _dllBase + Config.OFFSET_SD_INSTR;
            var dispSd = Marshal.ReadInt32(instrSd + 3);
            _ptrSubmapData = instrSd + 7 + dispSd;

            Log.Info($"[Hook] dllmoon.dll found. GameWork: {_ptrGameWork}, SubmapData: {_ptrSubmapData}");
            _engine.EnableHooks();
        }


        private static IntPtr DetourFont(int m)
        {
            int moji = m & 0xFFFF;
            if (moji == 32) moji = 0x8140;

            int offset = Compiler.GameSjisToOffset(moji);

            // 如果该字在字库范围内，返回 Buffer 地址
            if (offset >= Config.CurrentOffsetThreshold && offset < Config.MAX_FONT_SIZE)
            {
                return Config.FontBufferPtr + offset;
            }

            return _fontOrig(m);
        }

        // 通用文本替换逻辑
        private static IntPtr HandleTextHijack(string type, string key, IntPtr originalRetVal)
        {
            // 通知 UI
            if (UI.Instance != null)
            {
                UI.Instance.OnHit(type, key);
            }

            if (Config.TextIndex.TryGetValue(key, out int offset))
            {
                return Config.TextBufferPtr + offset;
            }

            return originalRetVal;
        }

        private static IntPtr DetourMsgLabel(IntPtr p1, IntPtr filePtr, IntPtr labelPtr)
        {
            IntPtr ret = _msgLabelOrig(p1, filePtr, labelPtr);

            try
            {
                string f = Marshal.PtrToStringAnsi(filePtr);
                string l = Marshal.PtrToStringAnsi(labelPtr);
                string key = $"{f}|{l}";
                return HandleTextHijack("Label", key, ret);
            }
            catch { return ret; }
        }

        private static IntPtr DetourMsg3Param(IntPtr p1, IntPtr filePtr, IntPtr labelPtr, int p3)
        {
            IntPtr ret = _msg3ParamOrig(p1, filePtr, labelPtr, p3);
            try
            {
                string f = Marshal.PtrToStringAnsi(filePtr);
                string l = Marshal.PtrToStringAnsi(labelPtr);
                string key = $"{f}|{l}|{p3}";
                return HandleTextHijack("3Param", key, ret);
            }
            catch { return ret; }
        }

        private static IntPtr DetourMsgByNo(IntPtr filePtr, int id)
        {
            IntPtr ret = _msgByNoOrig(filePtr, id);
            try
            {
                string f = Marshal.PtrToStringAnsi(filePtr);
                string key = $"{f}|{id}";
                return HandleTextHijack("ID", key, ret);
            }
            catch { return ret; }
        }

        private static void UpdateSceneName()
        {
            try
            {
                IntPtr gw = Marshal.ReadIntPtr(_ptrGameWork);
                if (gw == IntPtr.Zero)
                {
                    return;
                }

                // gw + 0x18 -> submapIdx
                int submapIdx = Marshal.ReadInt32(gw + 0x18);
                // Log.Info($"\t[Scene] SubmapIdx: {submapIdx}");

                // SubmapData lookup
                IntPtr submapEntry = _ptrSubmapData + (submapIdx * 24);
                int id = Marshal.ReadInt32(submapEntry + 4);
                // Log.Info($"\t[Scene] id: {id}");

                // gw + 0xA8 -> arrayBase
                IntPtr arrayBase = Marshal.ReadIntPtr(gw + 0xA8);
                if (arrayBase == IntPtr.Zero)
                {
                    // Log.Info($"[Scene] arrayBase is null, skipping update.");
                    return;
                }
                IntPtr finalPtr = Marshal.ReadIntPtr(arrayBase + (id * 8));
                if (finalPtr == IntPtr.Zero)
                {
                    // Log.Info($"[Scene] finalPtr is null, skipping update.");
                    return;
                }

                // Log.Info($"[Scene] SubmapIdx: {submapIdx}, ID: {id}, FinalPtr: {finalPtr}");

                if (finalPtr != IntPtr.Zero)
                {
                    // finalPtr + 0x60 -> Name String (UTF8/ASCII)
                    IntPtr namePtr = finalPtr + 0x60;

                    // 读取 C-String
                    Config.CurrentSceneName = ReadAnsiString(namePtr).Split('_')[0];

                    // Log.Info($"[Scene] {Config.CurrentSceneName}");
                }
            }
            catch(Exception ex)
            {
                Log.Info($"[Scene] Failed to update scene name: {ex.GetType().Name}: {ex.Message}\nStackTrace: {ex.StackTrace}");
            }
        }
        private static string ReadAnsiString(IntPtr ptr)
        {
            return Marshal.PtrToStringAnsi(ptr);
        }
        private static void DetourLoadTexture(int type, IntPtr locInfo, int size, IntPtr dataPtr, int unknownType)
        {
            // Log.Info($"[Texture] Load Texture: Type={type}, Size={size}");
            UpdateSceneName();
            // Log.Info($"[Texture] Scene Updated");

            if (type == 0 && size > 0)
            {
                bool shouldProcess = true;

                // 场景过滤
                // if (TextureManager.TargetScenes.Count > 0)
                // {
                //     if (!TextureManager.TargetScenes.Contains(Config.CurrentSceneName))
                //     {
                //         shouldProcess = false;
                //     }
                // }

                if (shouldProcess)
                {
                    ulong hash = TextureManager.ComputeHash(dataPtr, size);
                    if (TextureManager.Replacements.TryGetValue(hash, out byte[] modData))
                    {
                        if (modData.Length <= size)
                        {
                            Marshal.Copy(modData, 0, dataPtr, modData.Length);
                            // Log.Info($"[Texture] Replaced in {Config.CurrentSceneName} (Hash: {hash:X})");
                        }
                    }
                }
            }

            // Log.Info($"[Texture] Before call orig");
            _loadTextureOrig(type, locInfo, size, dataPtr, unknownType);
            // Log.Info($"[Texture] after call orig");
        }

        private static long DetourCheckTime()
        {
            float timeScale = Config.TimeScale;
            _timeAccumulator += timeScale;
            long lastResult = 0;
            int loopCount = 0;
            const int MAX_LOOPS = 5;

            while (_timeAccumulator >= 1.0f)
            {
                _timeAccumulator -= 1.0f;
                long result = _checkTimeOrig();
                // 3 = 昏倒
                if (Config.GodMode && result == 3)
                {
                    Log.Info("拦截了一次昏倒判定！已强制改为 0");
                    result = 0;
                }
                lastResult = result;

                if (lastResult != 0)
                {
                    _timeAccumulator = 0f;
                    break;
                }

                loopCount++;
                if (loopCount >= MAX_LOOPS) break;
            }

            return lastResult;
        }

        private static void DetourSetPlayerSpeed(int course, int speedX, int speedY)
        {
            float mult = Config.PlayerSpeedMultiplier;

            int newSpeedX = (int)(speedX * mult);
            int newSpeedY = (int)(speedY * mult);

            _setPlayerSpeedOrig(course, newSpeedX, newSpeedY);
        }
    }
}