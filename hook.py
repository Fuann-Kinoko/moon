import frida
import sys

# ================= 配置区域 =================
PROCESS_NAME = "moon.exe"
TARGET_DLL_KEYWORD = "dllmoon"

TARGET_FUNCS = {
    "getMessageWith3Param": [0x22B0, ['str', 'str', 'int']], # (filename, tablename, vari)
    "getMessageWithLabel":  [0x2320, ['str', 'str']],        # (filepath, labelname)
    "getMessage":           [0x21F0, ['str', 'int']]         # (filepath, num)
}
# ===========================================

js_code = f"""
function findDllBase(keyword) {{
    var modules = Process.enumerateModules();
    for (var i = 0; i < modules.length; i++) {{
        var m = modules[i];
        if (m.name.toLowerCase().includes(keyword.toLowerCase())) {{
            return m.base;
        }}
    }}
    return null;
}}

function hookTarget(baseAddr, funcName, offset, argTypes) {{
    var targetAddr = baseAddr.add(offset);

    // console.log("[+] Hooking " + funcName + " at " + targetAddr);

    Interceptor.attach(targetAddr, {{
        onEnter: function(args) {{
            this.funcName = funcName;
            this.argsValues = [];

            try {{
                for (var i = 0; i < argTypes.length; i++) {{
                    var type = argTypes[i];
                    var val = "unknown";

                    if (type === 'str') {{
                        val = args[i].readUtf8String();
                    }} else if (type === 'int') {{
                        val = args[i].toInt32();
                    }}
                    this.argsValues.push(val);
                }}
            }} catch(e) {{
                this.argsValues.push("[ArgError]");
            }}
        }},
        onLeave: function(retval) {{
            if (retval.isNull()) return;

            try {{
                var resultStr = retval.readUtf8String();

                if (resultStr && resultStr.length > 0) {{
                    var argsStr = this.argsValues.map(function(v){{
                        return (typeof v === 'string') ? '"' + v + '"' : v;
                    }}).join(", ");
                    console.log("[GET] " + this.funcName + "(" + argsStr + ") -> \\"" + resultStr + "\\"");
                }}
            }} catch(e) {{
                // console.log("[!] Err reading return: " + e);
            }}
        }}
    }});
}}

var baseAddr = findDllBase("{TARGET_DLL_KEYWORD}");

if (baseAddr) {{
    console.log("[+] Module Base: " + baseAddr);
    console.log("--------------------------------------------------");

    var targets = {str(TARGET_FUNCS)};

    for (var name in targets) {{
        var info = targets[name];
        var offset = info[0];
        var argsType = info[1];

        hookTarget(baseAddr, name, offset, argsType);
    }}

    console.log("[*] All hooks active. Waiting for game execution...");

}} else {{
    console.log("[!] Error: {TARGET_DLL_KEYWORD} not found.");
}}
"""

def on_message(message, data):
    if message['type'] == 'send':
        print(f"{message['payload']}")
    elif message['type'] == 'error':
        print(f"[JS Error] {message['stack']}")
    else:
        print(message)

try:
    session = frida.attach(PROCESS_NAME)
    script = session.create_script(js_code)
    script.on("message", on_message)
    script.load()
    sys.stdin.read()
except Exception as e:
    print(f"[ERROR] {e}")