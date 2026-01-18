import frida
import sys
import os

# ================= 配置 =================
PROCESS_NAME = "moon.exe"
DLL_NAME = "dllmoon.dll"
FONT_BIN = "hijack_font.bin"

GET_KJFADRS_OFFSET = 0x6AB50
# =======================================

if not os.path.exists(FONT_BIN):
    print(f"[!] 找不到 {FONT_BIN}，请先运行生成器。")
    sys.exit()

print(f"[*] 正在读取字库文件: {FONT_BIN} ...")
with open(FONT_BIN, "rb") as f:
    font_data = f.read()

font_hex = font_data.hex()
font_size = len(font_data)

print(f"[*] 字库大小: {font_size} bytes")
print(f"[*] Hex 字符串长度: {len(font_hex)} chars (准备嵌入 JS)")

js_code = f"""
var dllBase = null;
var modules = Process.enumerateModules();
for (var i = 0; i < modules.length; i++) {{
    if (modules[i].name.toLowerCase().includes("{DLL_NAME}")) {{
        dllBase = modules[i].base;
        break;
    }}
}}

function hexToBytes(hex) {{
    var len = hex.length / 2;
    var bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) {{
        bytes[i] = parseInt(hex.substring(i * 2, i * 2 + 2), 16);
    }}
    return bytes.buffer;
}}

if (dllBase) {{
    var funcAddr = dllBase.add({GET_KJFADRS_OFFSET});
    console.log("[+] DLL Base: " + dllBase);
    console.log("[+] Hooking getKJFadrs at: " + funcAddr);

    var fontSize = {font_size};
    var fontDataPtr = Memory.alloc(fontSize);

    console.log("[*] 分配堆内存: " + fontDataPtr);

    var fontHex = "{font_hex}";

    console.log("[*] 正在解析 Hex 字符串并写入内存...");

    var arrayBuffer = hexToBytes(fontHex);

    try {{
        fontDataPtr.writeByteArray(arrayBuffer);
        console.log("[+] 字库写入完成！");
    }} catch (e) {{
        console.log("[!] writeByteArray 失败，尝试 fallback 方法...");
        console.log(e);
        var view = new Uint8Array(arrayBuffer);
        for(var i=0; i<fontSize; i++) {{
            fontDataPtr.add(i).writeU8(view[i]);
        }}
        console.log("[+] Fallback 写入完成！");
    }}

    // ===============================================
    // Hook 逻辑
    // ===============================================
    Interceptor.attach(funcAddr, {{
        onEnter: function(args) {{
            this.moji = args[0].toInt32();
        }},
        onLeave: function(retval) {{
            var moji = this.moji;

            if ((moji & 0xFFFF) == 32) moji = -32448;

            var h = (moji >> 8) & 0xFF;
            var l = moji & 0xFF;

            h -= (h <= 0x9F) ? 0x71 : 0xB1;
            h = (h << 1) + 1;

            if (l > 0x7F) l -= 1;
            if (l >= 0x9E) {{
                l -= 0x7D;
                h += 1;
            }} else {{
                l -= 0x1F;
            }}

            var offset = 3072 * h + 32 * l;

            if (offset >= 0 && offset < fontSize) {{
                var newAddr = fontDataPtr.add(offset);
                retval.replace(newAddr);
            }}
        }}
    }});

    console.log("[*] Hook 已激活。");

}} else {{
    console.log("[!] 找不到 {DLL_NAME}");
}}
"""

def on_message(message, data):
    if message['type'] == 'send':
        print(f"[{message['type']}] {message['payload']}")
    elif message['type'] == 'error':
        print(f"[ERROR] {message['stack']}")
    else:
        print(message)

try:
    print(f"[*] 正在附加到 {PROCESS_NAME} ...")
    session = frida.attach(PROCESS_NAME)
    script = session.create_script(js_code)
    script.on("message", on_message)
    script.load()
    print("[*] 脚本运行中...")
    sys.stdin.read()
except Exception as e:
    print(f"[EXCEPTION] {e}")