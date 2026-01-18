import frida
import sys
import os

# ================= 配置 =================
PROCESS_NAME = "moon.exe"
DLL_NAME = "dllmoon.dll"

FONT_BIN = "DEV_custom_font.bin"
TEXT_BIN = "DEV_custom_text.bin"
INDEX_JS = "DEV_text_index.js"
OFFSET_JS = "DEV_text_offset.js"
DEBUG_TEXT_JS = "DEV_text_debug.js"
DEBUG_FONT_JS = "DEV_font_debug.js"

# 游戏函数偏移
OFFSET_GET_KJFADRS = 0x6AB50  # 字体
OFFSET_MSG_LABEL   = 0x1EB0   # Label
OFFSET_MSG_3PARAM  = 0x1DD0   # 3Param
# OFFSET_MSG_BY_NO = 0x1F70   # 这个似乎Hook不到，先保留
OFFSET_GET_MESSAGE = 0x21F0   # getMessage 包装函数，专门用于 ID 查找
# =======================================

def load_file_hex(path):
    with open(path, "rb") as f: return f.read().hex()
def load_file_text(path):
    with open(path, "r", encoding='utf-8') as f: return f.read()

print("[*] Loading resources...")
font_hex = load_file_hex(FONT_BIN)
text_hex = load_file_hex(TEXT_BIN)
js_deps = ""
for f in [INDEX_JS, OFFSET_JS, DEBUG_TEXT_JS, DEBUG_FONT_JS]:
    js_deps += load_file_text(f) + "\n"

font_size = len(font_hex) // 2
text_size = len(text_hex) // 2

js_code = f"""
var dllBase = null;
Process.enumerateModules().forEach(function(m){{
    if(m.name.toLowerCase().includes("{DLL_NAME}")) dllBase = m.base;
}});

function hexToBytes(hex) {{
    var len = hex.length / 2;
    var bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) bytes[i] = parseInt(hex.substring(i*2, i*2+2), 16);
    return bytes.buffer;
}}

{js_deps}

function gameSjisToOffset(moji) {{
    var h = (moji >> 8) & 0xFF;
    var l = moji & 0xFF;
    var v4 = (h < 0xE0) ? (h - 0x81) : (h - 0xC1);
    var v5 = v4 * 2;
    var n_1 = (l >= 0x80 && l <= 0x9E) ? (l - 1) : l;
    var v3, v6;
    if (n_1 < 0x9E) {{ v3 = n_1 - 0x1F; v6 = 0; }}
    else {{ v3 = n_1 - 0x7E; v6 = 1; }}
    var row = (v6 | v5);
    var cell = v3 - 33;
    return 3072 * row + 32 * cell;
}}

var lastTextKey = "";
var lastFontCode = 0;
var ignoredCodes = [0x817E, 0x8140, 32, 0x8145, 0x8141, 0x8142];

function shouldLogFont(code) {{
    for(var i=0; i<ignoredCodes.length; i++) if(code == ignoredCodes[i]) return false;
    if (code == lastFontCode) return false;
    lastFontCode = code;
    return true;
}}

function shouldLogText(key) {{
    if (key == lastTextKey) return false;
    lastTextKey = key;
    return true;
}}

if (dllBase) {{
    var fontFunc = dllBase.add({OFFSET_GET_KJFADRS});
    var msgLabelFunc = dllBase.add({OFFSET_MSG_LABEL});
    var msg3ParamFunc = dllBase.add({OFFSET_MSG_3PARAM});
    var msgByNoFunc   = dllBase.add({OFFSET_GET_MESSAGE}); // 替换为 getMessage

    var fontPtr = Memory.alloc({font_size});
    var textPtr = Memory.alloc({text_size});
    try {{
        fontPtr.writeByteArray(hexToBytes("{font_hex}"));
        textPtr.writeByteArray(hexToBytes("{text_hex}"));
        console.log("[+] Memory Injected.");
    }} catch(e) {{}}

    // --- Hook Font ---
    Interceptor.attach(fontFunc, {{
        onEnter: function(args) {{ this.m = args[0].toInt32(); }},
        onLeave: function(retval) {{
            var moji = this.m;
            if ((moji & 0xFFFF) == 32) moji = -32448;
            var originalMoji = moji & 0xFFFF;
            var offset = gameSjisToOffset(originalMoji);
            var isHijacked = (offset >= offsetThreshold && offset < {font_size});

            if (isHijacked) {{
                retval.replace(fontPtr.add(offset));
                if (shouldLogFont(originalMoji)) {{
                    var codeStr = originalMoji.toString();
                    var realChar = fontCodeDebug[codeStr];
                    var disp = realChar ? "【" + realChar + "】" : "(Proxy)";
                    console.log("[绘制] Code:" + originalMoji.toString(16) + " => " + disp);
                }}
            }}
        }}
    }});

    function handleTextHijack(sourceType, key, retval) {{
        var originalReturn = "<NULL>";
        try {{
            if (!retval.isNull()) {{
                originalReturn = retval.readUtf8String();
                if (!originalReturn) originalReturn = "<Binary/Mojibake>";
            }}
        }} catch(e) {{ originalReturn = "<ReadError>"; }}

        if (textIndex.hasOwnProperty(key)) {{
            var offset = textIndex[key];
            var translatedText = textDebug[key] || "<???>";

            retval.replace(textPtr.add(offset));

            if (shouldLogText(key)) {{
                console.log("===================================================");
                console.log("[命中:" + sourceType + "] Key: " + key);
                console.log("    [原游戏返回] " + originalReturn);
                console.log("    [汉化替换为] " + translatedText);
                console.log("===================================================");
            }}
        }} else {{
            // if (shouldLogText(key)) console.log("[未命中:" + sourceType + "] " + key + " -> " + originalReturn);
        }}
    }}

    // Hook 1: Label
    Interceptor.attach(msgLabelFunc, {{
        onEnter: function(args) {{
            try {{
                this.k = args[1].readUtf8String() + "|" + args[2].readUtf8String();
                console.log("[*] Label: " + this.k);
            }} catch(e){{}}
        }},
        onLeave: function(retval) {{ if(this.k) handleTextHijack("Label", this.k, retval); }}
    }});

    // Hook 2: 3Param
    Interceptor.attach(msg3ParamFunc, {{
        onEnter: function(args) {{
            try {{
                this.k = args[1].readUtf8String() + "|" + args[2].readUtf8String() + "|" + args[3].toInt32();
                console.log("[*] 3Param: " + this.k);
            }} catch(e){{}}
        }},
        onLeave: function(retval) {{ if(this.k) handleTextHijack("3Param", this.k, retval); }}
    }});

    // Hook 3: getMessage (ID Lookup)
    // getMessage(char* file, int id) -> args[0], args[1] (x64 fastcall)
    Interceptor.attach(msgByNoFunc, {{
        onEnter: function(args) {{
            try {{
                // args[0] 是 filepath (RCX), args[1] 是 int ID (RDX)
                this.k = args[0].readUtf8String() + "|" + args[1].toInt32();
                console.log("[*] getMessage: " + this.k);
            }} catch(e){{ this.k = null; }}
        }},
        onLeave: function(retval) {{
            if (this.k) handleTextHijack("MsgNo(Wrapper)", this.k, retval);
        }}
    }});

    console.log("[*] Hijack Active. Monitoring...");
}} else {{ console.log("[!] DLL Missing"); }}
"""

try:
    print(f"[*] Attaching to {PROCESS_NAME}...")
    session = frida.attach(PROCESS_NAME)
    script = session.create_script(js_code)
    def on_msg(m, d):
        if m['type'] == 'send': print(m['payload'])
        else: print(m)
    script.on("message", on_msg)
    script.load()
    sys.stdin.read()
except Exception as e: print(e)