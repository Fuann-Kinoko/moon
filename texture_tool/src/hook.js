// 导入 crypto-js 用于计算 MD5
import { md5 } from 'blueimp-md5';

var dllBase = null;
var ptrGameWork = null;
var ptrSubmapData = null;
var currentSceneName = "init";
var currentTexNo = -1;
var currentClutNo = -1;
var modData = {}; // 存储 MD5 -> 压缩纹理数据的映射

// 辅助函数：计算 MD5 (与 Python 保持一致)
function computeMD5(arrayBuffer) {
    const view = new Uint8Array(arrayBuffer);
    // blueimp-md5 可以直接处理 ArrayBuffer
    return md5(view);
}

function readUtf8(addr) {
    try {
        return addr.readUtf8String();
    } catch (e) {
        return "err";
    }
}

function updateSceneName() {
    if (!ptrGameWork || !ptrSubmapData) return;
    try {
        let gw = ptrGameWork.readPointer();
        if (gw.isNull()) return;
        let submapIdx = gw.add(0x18).readS32();
        let offset = submapIdx * 24;
        let id = ptrSubmapData.add(offset).add(4).readS32();
        let arrayBase = gw.add(0xA8).readPointer();
        let finalPtr = arrayBase.add(id * 8).readPointer();
        if (!finalPtr.isNull()) {
            let nameStr = readUtf8(finalPtr.add(0x60));
            let newSceneName = nameStr.split('_')[0];
            if (newSceneName !== currentSceneName) {
                currentSceneName = newSceneName;
                currentTexNo = -1;
                currentClutNo = -1;
            }
        }
    } catch (e) {}
}

// 查找 DLL 基址
var modules = Process.enumerateModules();
for (var i = 0; i < modules.length; i++) {
    if (modules[i].name.toLowerCase().includes("dllmoon.dll")) {
        dllBase = modules[i].base;

        // 计算 GameWork 指针
        var instrGw = dllBase.add(0x64798);
        var dispGw = instrGw.add(3).readS32();
        ptrGameWork = instrGw.add(7).add(dispGw);

        // 计算 SubmapData 指针
        var instrSd = dllBase.add(0x647A7);
        var dispSd = instrSd.add(3).readS32();
        ptrSubmapData = instrSd.add(7).add(dispSd);

        console.log(`[Frida] Found dllmoon.dll at ${dllBase}, GameWork: ${ptrGameWork}, SubmapData: ${ptrSubmapData}`);
        break;
    }
}

if (dllBase) {
    // Hook 纹理加载函数
    Interceptor.attach(dllBase.add(0x4310), {
        onEnter: function(args) {
            updateSceneName();
            var type = args[0].toInt32();
            var size = args[2].toInt32();
            var dataPtr = args[3];

            if (size <= 0) return;

            if (type === 0) { // 纹理数据
                var texKey = ((currentTexNo < 10) ? "0"+currentTexNo : currentTexNo);
                var key = currentSceneName + "_tex" + texKey;
                currentTexNo++;

                // 读取原始纹理数据
                var originalData = dataPtr.readByteArray(size);

                if (originalData) {
                    // 计算原始纹理的 MD5
                    var textureMD5 = computeMD5(originalData);

                    // 检查是否有对应的 Mod 数据
                    if (modData[textureMD5]) {
                        var modBytes = modData[textureMD5];
                        if (modBytes.length <= size) {
                            console.log(`[Frida] Injecting Mod for ${key} (MD5: ${textureMD5.substring(0, 8)}...)`);
                            dataPtr.writeByteArray(modBytes);
                            return; // 跳过原始数据发送
                        } else {
                            console.log(`[Frida] Mod too large for ${key}: ${modBytes.length} > ${size}`);
                        }
                    }

                    // 发送原始纹理数据到 Python 端
                    send({
                        "type": "raw",
                        "scene": currentSceneName,
                        "idx": currentTexNo - 1,
                        "size": size,
                        "md5": textureMD5 // 新增：发送 MD5
                    }, originalData);
                }

            } else if (type === 1) { // CLUT 数据
                currentClutNo++;

                // 发送 CLUT 数据到 Python 端
                var buf = dataPtr.readByteArray(size);
                if (buf) {
                    send({
                        "type": "clut",
                        "scene": currentSceneName,
                        "idx": currentClutNo - 1,
                        "size": size
                    }, buf);
                }
            }
        }
    });

    console.log("[Frida] Hook installed successfully");
} else {
    console.error("[Frida] dllmoon.dll not found!");
}

// 接收 Mod 数据更新
recv("update_mods", function(msg) {
    modData = msg.payload;
    console.log(`[Frida] Mod data updated, now has ${Object.keys(modData).length} entries`);

    // 调试：打印所有 MD5 哈希
    if (Object.keys(modData).length > 0) {
        console.log("[Frida] Available MD5 hashes:");
        Object.keys(modData).forEach((md5, i) => {
            console.log(`  ${i+1}. ${md5.substring(0, 16)}...`);
        });
    }
});

// 可选：接收调试命令
recv("debug", function(msg) {
    console.log("[Frida] Debug info:");
    console.log(`  Current scene: ${currentSceneName}`);
    console.log(`  Texture count: ${currentTexNo}`);
    console.log(`  CLUT count: ${currentClutNo}`);
    console.log(`  Mod entries: ${Object.keys(modData).length}`);
});