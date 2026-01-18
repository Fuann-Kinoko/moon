from PIL import Image, ImageFont, ImageDraw
import struct
import os

# ================= 配置区域 =================
FONT_PATH = "NewCinema-ext.ttf"
OUTPUT_BIN = "hijack_font.bin"
FONT_SIZE = 16
OFFSET_ADJUST = (0, -4)
# ===========================================

def sjis_to_jis(sjis_code):
    h = (sjis_code >> 8) & 0xFF
    l = sjis_code & 0xFF

    # 算法逻辑参考自标准 SJIS->JIS 转换
    h -= 0x71 if h <= 0x9F else 0xB1
    h = (h << 1) + 1

    if l > 0x7F:
        l -= 1

    if l >= 0x9E:
        l -= 0x7D
        h += 1
    else:
        l -= 0x1F

    return h, l

def render_char_to_bytes(font, char):
    """
    将单个字符渲染为 32 字节的 1-bit 数据
    """
    img = Image.new('1', (16, 16), 0)
    draw = ImageDraw.Draw(img)

    draw.text(OFFSET_ADJUST, char, font=font, fill=1)

    pixels = img.load()
    buffer = bytearray(32)

    for y in range(16):
        # 左半边 (0-7)
        b0 = 0
        for x in range(8):
            if pixels[x, y] > 0:
                b0 |= (1 << (7 - x))

        # 右半边 (8-15)
        b1 = 0
        for x in range(8):
            if pixels[x + 8, y] > 0:
                b1 |= (1 << (7 - x))

        buffer[y * 2] = b0
        buffer[y * 2 + 1] = b1

    return buffer

def main():
    print(f"[*] Loading font: {FONT_PATH}...")
    try:
        font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    except Exception as e:
        print(f"[!] 字体加载失败: {e}")
        return

    TOTAL_SIZE = 0x80000
    memory_blob = bytearray(TOTAL_SIZE)

    print("[*] 开始渲染字符...")
    count = 0

    ranges = [
        (0x81, 0x9F), # SJIS High Byte Range 1
        (0xE0, 0xEF)  # SJIS High Byte Range 2
    ]

    for h_sjis in range(0x81, 0xF0):
        if not ((0x81 <= h_sjis <= 0x9F) or (0xE0 <= h_sjis <= 0xEF)):
            continue

        for l_sjis in range(0x40, 0xFC):
            if l_sjis == 0x7F: continue # 0x7F 是 DEL，跳过
            sjis_code = (h_sjis << 8) | l_sjis
            try:
                try:
                    char_unicode = struct.pack('>H', sjis_code).decode('shift_jisx0213')
                except:
                    continue

                jis_h, jis_l = sjis_to_jis(sjis_code)
                offset = 3072 * jis_h + 32 * jis_l

                if offset + 32 > TOTAL_SIZE:
                    print(f"[!] Warning: Offset {offset} 超出范围")
                    continue

                # FIXME: 测试
                if char_unicode == '城':
                    char_unicode = '测'
                if char_unicode == '下':
                    char_unicode = '个'
                if char_unicode == '町':
                    char_unicode = '试'

                char_bytes = render_char_to_bytes(font, char_unicode)

                memory_blob[offset : offset+32] = char_bytes
                count += 1

            except Exception as e:
                # print(e)
                pass

    print(f"[+] 渲染完成！共处理 {count} 个字符。")

    with open(OUTPUT_BIN, "wb") as f:
        f.write(memory_blob)
    print(f"[+] 已保存到 {OUTPUT_BIN} (Size: {len(memory_blob)} bytes)")
    print("    请在 Frida 脚本中使用此文件。")

if __name__ == "__main__":
    main()