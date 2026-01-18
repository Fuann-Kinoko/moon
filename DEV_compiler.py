import json
import struct
import os
from PIL import Image, ImageFont, ImageDraw

# ================= 配置 =================
INPUT_JSON = "DEV_translation.json"
FONT_PATH = "NewCinema-ext.ttf"
FONT_BIN_OUT = "DEV_custom_font.bin"
TEXT_BIN_OUT = "DEV_custom_text.bin"
INDEX_JS_OUT = "DEV_text_index.js"
OFFSET_JS_OUT = "DEV_text_offset.js"
DEBUG_TEXT_JS_OUT = "DEV_text_debug.js"
DEBUG_FONT_JS_OUT = "DEV_font_debug.js"

FONT_SIZE = 16
OFFSET_ADJUST = (0, -4)
# =======================================

def is_kana_or_ascii(char):
    code = ord(char)
    if code <= 0x7F: return True
    if 0x3040 <= code <= 0x309F: return True
    if 0x30A0 <= code <= 0x30FF: return True
    if 0xFF61 <= code <= 0xFF9F: return True
    if 0x3000 <= code <= 0x303F: return True
    return False

def game_sjis_to_offset(sjis_code):
    h = (sjis_code >> 8) & 0xFF
    l = sjis_code & 0xFF
    if h < 0xE0: v4 = h - 0x81
    else: v4 = h - 0xC1
    v5 = v4 * 2
    n_1 = l - 1 if (l >= 0x80 and l <= 0x9E) else l
    if n_1 < 0x9E:
        v3 = n_1 - 0x1F
        v6 = 0
    else:
        v3 = n_1 - 0x7E
        v6 = 1
    row = (v6 | v5)
    cell = v3 - 33
    return 3072 * row + 32 * cell

def yield_real_sjis_chars():
    ranges = [
        # 第一水準漢字（非漢字区）
        (0x889F, 0x9872),  # 亜-熙
        # 第二水準漢字
        (0x989F, 0x9FFC),  # 亠-腕
        (0xE040, 0xEAA4),  # 弌-滌
    ]

    for start, end in ranges:
        for code in range(start, end + 1):
            h = (code >> 8) & 0xFF
            l = code & 0xFF

            if l == 0x7F or (0x80 <= l <= 0x9F):
                continue

            if h == 0x8F:
                if not (0x40 <= l <= 0x7E or 0x80 <= l <= 0xFC):
                    continue

            sjis_bytes = struct.pack('>H', code)

            try:
                char_uni = sjis_bytes.decode('shift_jis', errors='strict')
                yield code, char_uni
            except UnicodeDecodeError:
                continue
            except Exception as e:
                print(f"[*] Error decoding {code:04X}: {e}")
                continue

def render_char(font, char):
    img = Image.new('1', (16, 16), 0)
    draw = ImageDraw.Draw(img)
    draw.text(OFFSET_ADJUST, char, font=font, fill=1)
    pixels = img.load()
    buffer = bytearray(32)
    for y in range(16):
        b0 = 0; b1 = 0
        for x in range(8):
            if pixels[x, y]: b0 |= (1 << (7 - x)) # type: ignore
            if pixels[x+8, y]: b1 |= (1 << (7 - x)) # type: ignore
        buffer[y*2] = b0
        buffer[y*2+1] = b1
    return buffer

def main():
    print("[*] Starting UTF-8 Tunneling Compiler (Fixed Debug Map)...")

    with open(INPUT_JSON, 'r', encoding='utf-8') as f:
        entries = json.load(f)

    charset = set()
    for entry in entries:
        for char in entry['text']:
            if not is_kana_or_ascii(char):
                if char in "[]npigmelvut": continue
                charset.add(char)

    sorted_chars = sorted(list(charset))
    print(f"[*] Need to map {len(sorted_chars)} Chinese chars.")

    char_to_proxy = {}
    proxy_to_sjis_code = {}

    code_gen = yield_real_sjis_chars()
    font_blob = bytearray(0x80000)
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    first_offset = -1

    for ch_chinese in sorted_chars:
        try:
            sjis_code, ch_proxy = next(code_gen)
            char_to_proxy[ch_chinese] = ch_proxy
            proxy_to_sjis_code[ch_proxy] = sjis_code

            bitmap = render_char(font, ch_chinese)
            offset = game_sjis_to_offset(sjis_code)

            if first_offset == -1: first_offset = offset

            if offset + 32 <= len(font_blob):
                font_blob[offset:offset+32] = bitmap
        except StopIteration:
            break

    text_blob = bytearray()
    text_index = {}
    text_debug_map = {}
    variant_counters = {}

    for entry in entries:
        original_text = entry['text']
        final_str = ""
        i = 0
        while i < len(original_text):
            char = original_text[i]
            if char == '[':
                end = original_text.find(']', i)
                if end != -1:
                    tag = original_text[i:end+1]
                    final_str += tag
                    i = end + 1
                    continue
            if char in char_to_proxy:
                final_str += char_to_proxy[char]
            else:
                final_str += char
            i += 1

        encoded_bytes = final_str.encode('utf-8') + b'\x00'
        offset = len(text_blob)
        text_blob.extend(encoded_bytes)

        f_name = entry.get('file', '')
        l_name = entry.get('label', '')
        combo = (f_name, l_name)
        if combo not in variant_counters: variant_counters[combo] = 0
        v_idx = variant_counters[combo]
        variant_counters[combo] += 1

        # 1. 3Param Key
        key_3p = f"{f_name}|{l_name}|{v_idx}"
        text_index[key_3p] = offset
        text_debug_map[key_3p] = original_text # 存入 Debug

        # 2. Label Key (Default)
        if v_idx == 0:
            key_def = f"{f_name}|{l_name}"
            text_index[key_def] = offset
            text_debug_map[key_def] = original_text

        # 3. ID Key
        if 'id' in entry:
            key_id = f"{f_name}|{entry['id']}"
            text_index[key_id] = offset
            text_debug_map[key_id] = original_text # 存入 Debug

    with open(FONT_BIN_OUT, 'wb') as f: f.write(font_blob)
    with open(TEXT_BIN_OUT, 'wb') as f: f.write(text_blob)
    with open(INDEX_JS_OUT, 'w', encoding='utf-8') as f:
        f.write("var textIndex = " + json.dumps(text_index, ensure_ascii=False) + ";")
    with open(DEBUG_TEXT_JS_OUT, 'w', encoding='utf-8') as f:
        f.write("var textDebug = " + json.dumps(text_debug_map, ensure_ascii=False) + ";")

    reverse_map = {}
    for ch_cn, ch_proxy in char_to_proxy.items():
        code = proxy_to_sjis_code[ch_proxy]
        reverse_map[str(code)] = ch_cn

    with open(DEBUG_FONT_JS_OUT, 'w', encoding='utf-8') as f:
        f.write("var fontCodeDebug = " + json.dumps(reverse_map, ensure_ascii=False) + ";")
    with open(OFFSET_JS_OUT, 'w', encoding='utf-8') as f:
        f.write(f"var offsetThreshold = {first_offset};")

    print("[+] Fixed Compiler Done.")

if __name__ == "__main__":
    main()