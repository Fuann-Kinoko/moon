class MD5 {
  static compute(input, key, raw) {
    if (input instanceof ArrayBuffer) {
      return MD5._computeFromArrayBuffer(input, key, raw);
    } else if (typeof input === 'string') {
      return MD5._computeFromString(input, key, raw);
    } else {
      throw new TypeError('输入必须是字符串或ArrayBuffer');
    }
  }

  /**
   * 从字符串计算MD5
   */
  static _computeFromString(string, key, raw) {
    if (!key) {
      if (!raw) {
        return MD5.hexMD5(string);
      }
      return MD5.rawMD5(string);
    }
    if (!raw) {
      return MD5.hexHMACMD5(key, string);
    }
    return MD5.rawHMACMD5(key, string);
  }

  /**
   * 从ArrayBuffer计算MD5
   */
  static _computeFromArrayBuffer(arrayBuffer, key, raw) {
    // 将ArrayBuffer转换为字符串
    const bytes = new Uint8Array(arrayBuffer);
    let binaryString = '';
    for (let i = 0; i < bytes.length; i++) {
      binaryString += String.fromCharCode(bytes[i]);
    }

    // 计算MD5
    if (!key) {
      if (!raw) {
        return MD5.hexMD5(binaryString);
      }
      return MD5.rawMD5(binaryString);
    }
    if (!raw) {
      return MD5.hexHMACMD5(key, binaryString);
    }
    return MD5.rawHMACMD5(key, binaryString);
  }

  /**
   * Add integers, wrapping at 2^32.
   * This uses 16-bit operations internally to work around bugs in interpreters.
   *
   * @param {number} x First integer
   * @param {number} y Second integer
   * @returns {number} Sum
   */
  static safeAdd(x, y) {
    var lsw = (x & 0xffff) + (y & 0xffff)
    var msw = (x >> 16) + (y >> 16) + (lsw >> 16)
    return (msw << 16) | (lsw & 0xffff)
  }

  /**
   * Bitwise rotate a 32-bit number to the left.
   *
   * @param {number} num 32-bit number
   * @param {number} cnt Rotation count
   * @returns {number} Rotated number
   */
  static bitRotateLeft(num, cnt) {
    return (num << cnt) | (num >>> (32 - cnt))
  }

  /**
   * Basic operation the algorithm uses.
   *
   * @param {number} q q
   * @param {number} a a
   * @param {number} b b
   * @param {number} x x
   * @param {number} s s
   * @param {number} t t
   * @returns {number} Result
   */
  static md5cmn(q, a, b, x, s, t) {
    return MD5.safeAdd(MD5.bitRotateLeft(MD5.safeAdd(MD5.safeAdd(a, q), MD5.safeAdd(x, t)), s), b);
  }
  /**
   * Basic operation the algorithm uses.
   *
   * @param {number} a a
   * @param {number} b b
   * @param {number} c c
   * @param {number} d d
   * @param {number} x x
   * @param {number} s s
   * @param {number} t t
   * @returns {number} Result
   */
  static md5ff(a, b, c, d, x, s, t) {
    return MD5.md5cmn((b & c) | (~b & d), a, b, x, s, t);
  }
  /**
   * Basic operation the algorithm uses.
   *
   * @param {number} a a
   * @param {number} b b
   * @param {number} c c
   * @param {number} d d
   * @param {number} x x
   * @param {number} s s
   * @param {number} t t
   * @returns {number} Result
   */
  static md5gg(a, b, c, d, x, s, t) {
    return MD5.md5cmn((b & d) | (c & ~d), a, b, x, s, t)
  }
  /**
   * Basic operation the algorithm uses.
   *
   * @param {number} a a
   * @param {number} b b
   * @param {number} c c
   * @param {number} d d
   * @param {number} x x
   * @param {number} s s
   * @param {number} t t
   * @returns {number} Result
   */
  static md5hh(a, b, c, d, x, s, t) {
    return MD5.md5cmn(b ^ c ^ d, a, b, x, s, t)
  }
  /**
   * Basic operation the algorithm uses.
   *
   * @param {number} a a
   * @param {number} b b
   * @param {number} c c
   * @param {number} d d
   * @param {number} x x
   * @param {number} s s
   * @param {number} t t
   * @returns {number} Result
   */
  static md5ii(a, b, c, d, x, s, t) {
    return MD5.md5cmn(c ^ (b | ~d), a, b, x, s, t)
  }

  /**
   * Calculate the MD5 of an array of little-endian words, and a bit length.
   *
   * @param {Array} x Array of little-endian words
   * @param {number} len Bit length
   * @returns {Array<number>} MD5 Array
   */
  static binlMD5(x, len) {
    /* append padding */
    x[len >> 5] |= 0x80 << len % 32
    x[(((len + 64) >>> 9) << 4) + 14] = len

    var i
    var olda
    var oldb
    var oldc
    var oldd
    var a = 1732584193
    var b = -271733879
    var c = -1732584194
    var d = 271733878

    for (i = 0; i < x.length; i += 16) {
      olda = a
      oldb = b
      oldc = c
      oldd = d

      a = MD5.md5ff(a, b, c, d, x[i], 7, -680876936)
      d = MD5.md5ff(d, a, b, c, x[i + 1], 12, -389564586)
      c = MD5.md5ff(c, d, a, b, x[i + 2], 17, 606105819)
      b = MD5.md5ff(b, c, d, a, x[i + 3], 22, -1044525330)
      a = MD5.md5ff(a, b, c, d, x[i + 4], 7, -176418897)
      d = MD5.md5ff(d, a, b, c, x[i + 5], 12, 1200080426)
      c = MD5.md5ff(c, d, a, b, x[i + 6], 17, -1473231341)
      b = MD5.md5ff(b, c, d, a, x[i + 7], 22, -45705983)
      a = MD5.md5ff(a, b, c, d, x[i + 8], 7, 1770035416)
      d = MD5.md5ff(d, a, b, c, x[i + 9], 12, -1958414417)
      c = MD5.md5ff(c, d, a, b, x[i + 10], 17, -42063)
      b = MD5.md5ff(b, c, d, a, x[i + 11], 22, -1990404162)
      a = MD5.md5ff(a, b, c, d, x[i + 12], 7, 1804603682)
      d = MD5.md5ff(d, a, b, c, x[i + 13], 12, -40341101)
      c = MD5.md5ff(c, d, a, b, x[i + 14], 17, -1502002290)
      b = MD5.md5ff(b, c, d, a, x[i + 15], 22, 1236535329)

      a =MD5.md5gg(a, b, c, d, x[i + 1], 5, -165796510)
      d =MD5.md5gg(d, a, b, c, x[i + 6], 9, -1069501632)
      c =MD5.md5gg(c, d, a, b, x[i + 11], 14, 643717713)
      b =MD5.md5gg(b, c, d, a, x[i], 20, -373897302)
      a =MD5.md5gg(a, b, c, d, x[i + 5], 5, -701558691)
      d =MD5.md5gg(d, a, b, c, x[i + 10], 9, 38016083)
      c =MD5.md5gg(c, d, a, b, x[i + 15], 14, -660478335)
      b =MD5.md5gg(b, c, d, a, x[i + 4], 20, -405537848)
      a =MD5.md5gg(a, b, c, d, x[i + 9], 5, 568446438)
      d =MD5.md5gg(d, a, b, c, x[i + 14], 9, -1019803690)
      c =MD5.md5gg(c, d, a, b, x[i + 3], 14, -187363961)
      b =MD5.md5gg(b, c, d, a, x[i + 8], 20, 1163531501)
      a =MD5.md5gg(a, b, c, d, x[i + 13], 5, -1444681467)
      d =MD5.md5gg(d, a, b, c, x[i + 2], 9, -51403784)
      c =MD5.md5gg(c, d, a, b, x[i + 7], 14, 1735328473)
      b =MD5.md5gg(b, c, d, a, x[i + 12], 20, -1926607734)

      a =MD5.md5hh(a, b, c, d, x[i + 5], 4, -378558)
      d =MD5.md5hh(d, a, b, c, x[i + 8], 11, -2022574463)
      c =MD5.md5hh(c, d, a, b, x[i + 11], 16, 1839030562)
      b =MD5.md5hh(b, c, d, a, x[i + 14], 23, -35309556)
      a =MD5.md5hh(a, b, c, d, x[i + 1], 4, -1530992060)
      d =MD5.md5hh(d, a, b, c, x[i + 4], 11, 1272893353)
      c =MD5.md5hh(c, d, a, b, x[i + 7], 16, -155497632)
      b =MD5.md5hh(b, c, d, a, x[i + 10], 23, -1094730640)
      a =MD5.md5hh(a, b, c, d, x[i + 13], 4, 681279174)
      d =MD5.md5hh(d, a, b, c, x[i], 11, -358537222)
      c =MD5.md5hh(c, d, a, b, x[i + 3], 16, -722521979)
      b =MD5.md5hh(b, c, d, a, x[i + 6], 23, 76029189)
      a =MD5.md5hh(a, b, c, d, x[i + 9], 4, -640364487)
      d =MD5.md5hh(d, a, b, c, x[i + 12], 11, -421815835)
      c =MD5.md5hh(c, d, a, b, x[i + 15], 16, 530742520)
      b =MD5.md5hh(b, c, d, a, x[i + 2], 23, -995338651)

      a =MD5.md5ii(a, b, c, d, x[i], 6, -198630844)
      d =MD5.md5ii(d, a, b, c, x[i + 7], 10, 1126891415)
      c =MD5.md5ii(c, d, a, b, x[i + 14], 15, -1416354905)
      b =MD5.md5ii(b, c, d, a, x[i + 5], 21, -57434055)
      a =MD5.md5ii(a, b, c, d, x[i + 12], 6, 1700485571)
      d =MD5.md5ii(d, a, b, c, x[i + 3], 10, -1894986606)
      c =MD5.md5ii(c, d, a, b, x[i + 10], 15, -1051523)
      b =MD5.md5ii(b, c, d, a, x[i + 1], 21, -2054922799)
      a =MD5.md5ii(a, b, c, d, x[i + 8], 6, 1873313359)
      d =MD5.md5ii(d, a, b, c, x[i + 15], 10, -30611744)
      c =MD5.md5ii(c, d, a, b, x[i + 6], 15, -1560198380)
      b =MD5.md5ii(b, c, d, a, x[i + 13], 21, 1309151649)
      a =MD5.md5ii(a, b, c, d, x[i + 4], 6, -145523070)
      d =MD5.md5ii(d, a, b, c, x[i + 11], 10, -1120210379)
      c =MD5.md5ii(c, d, a, b, x[i + 2], 15, 718787259)
      b =MD5.md5ii(b, c, d, a, x[i + 9], 21, -343485551)

      a =MD5.safeAdd(a, olda)
      b =MD5.safeAdd(b, oldb)
      c =MD5.safeAdd(c, oldc)
      d =MD5.safeAdd(d, oldd)
    }
    return [a, b, c, d]
  }

  /**
   * Convert an array of little-endian words to a string
   *
   * @param {Array<number>} input MD5 Array
   * @returns {string} MD5 string
   */
  static binl2rstr(input) {
    var i
    var output = ''
    var length32 = input.length * 32
    for (i = 0; i < length32; i += 8) {
      output += String.fromCharCode((input[i >> 5] >>> i % 32) & 0xff)
    }
    return output
  }

  /**
   * Convert a raw string to an array of little-endian words
   * Characters >255 have their high-byte silently ignored.
   *
   * @param {string} input Raw input string
   * @returns {Array<number>} Array of little-endian words
   */
  static rstr2binl(input) {
    var i
    var output = []
    output[(input.length >> 2) - 1] = undefined
    for (i = 0; i < output.length; i += 1) {
      output[i] = 0
    }
    var length8 = input.length * 8
    for (i = 0; i < length8; i += 8) {
      output[i >> 5] |= (input.charCodeAt(i / 8) & 0xff) << i % 32
    }
    return output
  }

  /**
   * Calculate the MD5 of a raw string
   *
   * @param {string} s Input string
   * @returns {string} Raw MD5 string
   */
  static rstrMD5(s) {
    return MD5.binl2rstr(MD5.binlMD5(MD5.rstr2binl(s), s.length * 8))
  }

  /**
   * Calculates the HMAC-MD5 of a key and some data (raw strings)
   *
   * @param {string} key HMAC key
   * @param {string} data Raw input string
   * @returns {string} Raw MD5 string
   */
  static rstrHMACMD5(key, data) {
    var i
    var bkey = MD5.rstr2binl(key)
    var ipad = []
    var opad = []
    var hash
    ipad[15] = opad[15] = undefined
    if (bkey.length > 16) {
      bkey = MD5.binlMD5(bkey, key.length * 8)
    }
    for (i = 0; i < 16; i += 1) {
      ipad[i] = bkey[i] ^ 0x36363636
      opad[i] = bkey[i] ^ 0x5c5c5c5c
    }
    hash = MD5.binlMD5(ipad.concat(MD5.rstr2binl(data)), 512 + data.length * 8)
    return MD5.binl2rstr(MD5.binlMD5(opad.concat(hash), 512 + 128))
  }

  /**
   * Convert a raw string to a hex string
   *
   * @param {string} input Raw input string
   * @returns {string} Hex encoded string
   */
  static rstr2hex(input) {
    var hexTab = '0123456789abcdef'
    var output = ''
    var x
    var i
    for (i = 0; i < input.length; i += 1) {
      x = input.charCodeAt(i)
      output += hexTab.charAt((x >>> 4) & 0x0f) + hexTab.charAt(x & 0x0f)
    }
    return output
  }

  /**
   * Encode a string as UTF-8
   *
   * @param {string} input Input string
   * @returns {string} UTF8 string
   */
  static str2rstrUTF8(input) {
    return unescape(encodeURIComponent(input))
  }

  /**
   * Encodes input string as raw MD5 string
   *
   * @param {string} s Input string
   * @returns {string} Raw MD5 string
   */
  static rawMD5(s) {
    return MD5.rstrMD5(MD5.str2rstrUTF8(s))
  }
  /**
   * Encodes input string as Hex encoded string
   *
   * @param {string} s Input string
   * @returns {string} Hex encoded string
   */
  static hexMD5(s) {
    return MD5.rstr2hex(MD5.rawMD5(s))
  }
  /**
   * Calculates the raw HMAC-MD5 for the given key and data
   *
   * @param {string} k HMAC key
   * @param {string} d Input string
   * @returns {string} Raw MD5 string
   */
  static rawHMACMD5(k, d) {
    return MD5.rstrHMACMD5(MD5.str2rstrUTF8(k), MD5.str2rstrUTF8(d))
  }
  /**
   * Calculates the Hex encoded HMAC-MD5 for the given key and data
   *
   * @param {string} k HMAC key
   * @param {string} d Input string
   * @returns {string} Raw MD5 string
   */
  static hexHMACMD5(k, d) {
    return MD5.rstr2hex(MD5.rawHMACMD5(k, d))
  }
}

console.log("[LOG]", 'hello');
console.log("[LOG]", MD5.compute('hello world'));

var dllBase = null;
var ptrGameWork = null;
var ptrSubmapData = null;
var currentSceneName = "init";
var currentTexNo = 0;
var currentClutNo = 0;
var modData = {}; // 存储 MD5 -> 压缩纹理数据的映射
function readUtf8(addr) {
    try {
        return addr.readUtf8String();
    }
    catch (e) {
        return "err";
    }
}
function updateSceneName() {
    if (!ptrGameWork || !ptrSubmapData)
        return;
    try {
        let gw = ptrGameWork.readPointer();
        if (gw.isNull())
            return;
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
                currentTexNo = 0;
                currentClutNo = 0;
            }
        }
    }
    catch (e) { }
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
        onEnter: function (args) {
            updateSceneName();
            var type = args[0].toInt32();
            var size = args[2].toInt32();
            var dataPtr = args[3];
            if (size <= 0)
                return;
            // console.log(`[Frida] Loading texture/clut of type ${type} with size ${size}`)
            if (type === 0) { // 纹理数据
                var texKey = ((currentTexNo < 10) ? "0" + currentTexNo : currentTexNo);
                var key = currentSceneName + "_tex" + texKey;
                currentTexNo++;
                // 读取原始纹理数据
                var originalData = dataPtr.readByteArray(size);
                if (originalData) {
                    // 计算原始纹理的 MD5
                    // console.log(`[Frida] texture before md5`)
                    var textureMD5 = MD5.compute(originalData);
                    console.log(`[Frida] current hooked texture: ${key} (${textureMD5.substring(0, 8)})`)
                    // 检查是否有对应的 Mod 数据
                    if (modData[textureMD5]) {
                        var modBytes = modData[textureMD5];
                        if (modBytes.length <= size) {
                            send({
                                "type": "raw",
                                "scene": currentSceneName,
                                "idx": currentTexNo,
                                "size": size,
                                "md5": textureMD5
                            }, originalData);
                            console.log(`[Frida] Injecting Mod for ${key} (MD5: ${textureMD5.substring(0, 8)}...)`);
                            dataPtr.writeByteArray(modBytes);
                            return;
                        }
                        else {
                            console.log(`[Frida] Mod too large for ${key}: ${modBytes.length} > ${size}`);
                        }
                    }
                    // 发送原始纹理数据
                    send({
                        "type": "raw",
                        "scene": currentSceneName,
                        "idx": currentTexNo,
                        "size": size,
                        "md5": textureMD5
                    }, originalData);
                }
            }
            else if (type === 1) { // CLUT 数据
                currentClutNo++;
                // 发送 CLUT 数据
                var buf = dataPtr.readByteArray(size);
                if (buf) {
                    send({
                        "type": "clut",
                        "scene": currentSceneName,
                        "idx": currentClutNo,
                        "size": size
                    }, buf);
                }
            }
        }
    });
    console.log("[Frida] Hook installed successfully");
}
else {
    console.error("[Frida] dllmoon.dll not found!");
}
recv("update_mods", function (msg) {
    modData = msg.payload;
    console.log(`[Frida] Mod data updated, now has ${Object.keys(modData).length} entries`);
    if (Object.keys(modData).length > 0) {
        console.log("[Frida] Available MD5 hashes:");
        Object.keys(modData).forEach((md5, i) => {
            console.log(`  ${i + 1}. ${md5.substring(0, 16)}...`);
        });
    }
});
recv("debug", function (msg) {
    console.log("[Frida] Debug info:");
    console.log(`  Current scene: ${currentSceneName}`);
    console.log(`  Texture count: ${currentTexNo}`);
    console.log(`  CLUT count: ${currentClutNo}`);
    console.log(`  Mod entries: ${Object.keys(modData).length}`);
});
