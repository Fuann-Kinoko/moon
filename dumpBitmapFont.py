import frida
import sys
import struct
import os

# ================= 配置区域 =================
PROCESS_NAME = "moon.exe"
DLL_NAME = "dllmoon.dll"

GET_KADDR_OFFSET = 0x692B0
# ===========================================

js_code_v2 = f"""
var dllBase = null;
var modules = Process.enumerateModules();
for (var i = 0; i < modules.length; i++) {{
    if (modules[i].name.toLowerCase().includes("{DLL_NAME}")) {{
        dllBase = modules[i].base;
        break;
    }}
}}

if (dllBase) {{
    var funcAddr = dllBase.add({GET_KADDR_OFFSET});
    var get_kaddr = new NativeFunction(funcAddr, 'pointer', ['int64']);

    function dump_mem(moji_code, filename, bytes_to_read) {{
        var ptr = get_kaddr(moji_code);
        if (ptr.isNull()) return;

        console.log("[*] Dumping " + filename + " from " + ptr);
        var buf = ptr.readByteArray(bytes_to_read);

        send({{ "type": "save", "name": filename }}, buf);
    }}

    dump_mem(0x824F, "font_suuji.bin", 32 * 10);
    dump_mem(0x8260, "font_alpha.bin", 32 * 60);
    dump_mem(0x889F, "font_kanji.bin", 300 * 1024);
}}
"""

def on_message_v2(message, data):
    if message['type'] == 'send':
        payload = message['payload']
        if payload['type'] == 'save':
            name = payload['name']
            with open(name, "wb") as f:
                f.write(data)
            print(f"[+] Saved {name} ({len(data)} bytes)")

try:
    print(f"[*] Attaching to {PROCESS_NAME}...")
    session = frida.attach(PROCESS_NAME)
    script = session.create_script(js_code_v2)
    script.on("message", on_message_v2)
    script.load()
    print("[*] 脚本运行中...")
    sys.stdin.read()
except Exception as e:
    print(f"[ERROR] {e}")