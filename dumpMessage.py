import frida
import sys
import json
import codecs

# ================= 配置区域 =================
PROCESS_NAME = "moon.exe"
TARGET_DLL = "dllmoon.dll"
FUNC_OFFSET = 0x1EB0
# ===========================================

js_code = f"""
var dumpedPtrs = [];

function dumpMessageDic(thisPtr, baseAddrStr) {{
    console.log("[*] 正在解析 MessageDic 结构体: " + thisPtr);

    try {{
        // 1. 读取成员变量
        var stringBase = thisPtr.add(24).readPointer();
        var count = thisPtr.add(32).readU32();
        var entriesPtr = thisPtr.add(40).readPointer();

        console.log("    StringBase: " + stringBase);
        console.log("    Count: " + count);
        console.log("    EntriesPtr: " + entriesPtr);

        if (count > 100000 || count <= 0) {{
            console.log("[!] 警告: Count 数量异常 (" + count + ")，可能是错误的指针，跳过。");
            return;
        }}

        var results = [];

        // struct size 12 * 4 = 48 bytes
        for (var i = 0; i < count; i++) {{
            var currentEntry = entriesPtr.add(i * 48);

            var offsetFile = currentEntry.add(0x20).readU32();
            var offsetLabel = currentEntry.add(0x24).readU32();
            var offsetText = currentEntry.add(0x28).readU32();
            var offsetTextNum = currentEntry.add(0x2C).readU32();

            var strFile = stringBase.add(offsetFile).readUtf8String();
            var strLabel = stringBase.add(offsetLabel).readUtf8String();
            var strText = stringBase.add(offsetText).readUtf8String();

            results.push({{
                "file": strFile,
                "label": strLabel,
                "id": offsetTextNum,
                "text": strText,
                "translation": ""
            }});
        }}

        send({{
            "type": "dump_result",
            "address": thisPtr.toString(),
            "data": results
        }});

        console.log("[+] Dump 完成！共 " + results.length + " 条。");

    }} catch (e) {{
        console.log("[!] Dump 失败: " + e);
    }}
}}

var dllBase = null;
var modules = Process.enumerateModules();
for (var i = 0; i < modules.length; i++) {{
    if (modules[i].name.toLowerCase().includes("{TARGET_DLL}")) {{
        dllBase = modules[i].base;
        break;
    }}
}}

if (dllBase) {{
    var targetAddr = dllBase.add({FUNC_OFFSET});
    console.log("[+] Hooking MessageDic::stringByPathAndLabel at " + targetAddr);

    Interceptor.attach(targetAddr, {{
        onEnter: function(args) {{
            // args[0] 是 rcx，即 this 指针 (MessageDic 对象)
            var thisPtr = args[0];

            var ptrStr = thisPtr.toString();
            if (dumpedPtrs.indexOf(ptrStr) === -1) {{
                dumpedPtrs.push(ptrStr);
                dumpMessageDic(thisPtr);
            }}
        }}
    }});
}} else {{
    console.log("[!] 找不到 DLL: {TARGET_DLL}");
}}
"""

def on_message(message, data):
    if message['type'] == 'send':
        payload = message['payload']
        if isinstance(payload, dict) and payload.get('type') == 'dump_result':
            addr = payload['address']
            entries = payload['data']
            filename = f"dump_strings_{addr}.json"

            print(f"\n[PY] 接收到数据，正在写入文件: {filename} ...")

            try:
                with codecs.open(filename, 'w', 'utf-8') as f:
                    json.dump(entries, f, ensure_ascii=False, indent=2)
                print(f"[PY] 写入成功！包含 {len(entries)} 条文本。")
            except Exception as e:
                print(f"[PY] 写入文件失败: {e}")

        else:
            print(f"[JS] {payload}")
    elif message['type'] == 'error':
        print(f"[JS Error] {message['stack']}")
    else:
        print(message)

try:
    print(f"[*] Attaching to {PROCESS_NAME}...")
    session = frida.attach(PROCESS_NAME)
    script = session.create_script(js_code)
    script.on("message", on_message)
    script.load()
    print("[*] 脚本运行中。请进入游戏触发任意对话...")
    sys.stdin.read()
except Exception as e:
    print(f"[ERROR] {e}")