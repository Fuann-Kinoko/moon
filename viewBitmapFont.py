from PIL import Image, ImageDraw
import os
import sys

# JIS 编码 = 94x94 的矩阵
# 有很多空区: 3072 * High + 32 * Low。
# (上一区的字没填满 94 个)

OFFSET_ADJUST = 0
CHARS_PER_ROW = 16

def render_font_strict(bin_file, offset_fix=0):
    if not os.path.exists(bin_file):
        print(f"[!] 找不到文件: {bin_file}")
        return

    with open(bin_file, "rb") as f:
        all_data = f.read()

    if offset_fix > 0:
        data = all_data[offset_fix:]
        print(f"[*] 已应用起始偏移修正: 跳过前 {offset_fix} 字节")
    else:
        data = all_data

    # 每个字符 32 字节 (16行 x 2字节)
    char_size = 32
    total_chars = len(data) // char_size

    if total_chars == 0:
        print("[!] 数据不足以构成一个字符")
        return

    print(f"[*] 解析文件: {bin_file}")
    print(f"[*] 包含字符数: {total_chars}")

    # 计算画布大小
    rows = (total_chars + CHARS_PER_ROW - 1) // CHARS_PER_ROW
    cell_w, cell_h = 16, 16

    img = Image.new('RGB', (CHARS_PER_ROW * cell_w, rows * cell_h), (0, 0, 0))
    pixels = img.load()

    for i in range(total_chars):
        char_bytes = data[i * char_size : (i + 1) * char_size]

        base_x = (i % CHARS_PER_ROW) * cell_w
        base_y = (i // CHARS_PER_ROW) * cell_h

        # 开始绘制 16x16
        # [Byte 0: 左半边 8px] [Byte 1: 右半边 8px]
        for y in range(16):
            byte_left = char_bytes[y * 2]
            byte_right = char_bytes[y * 2 + 1]

            # Bit 7 是 x=0, Bit 0 是 x=7
            for bit in range(8):
                if (byte_left >> (7 - bit)) & 1:
                    pixels[base_x + bit, base_y + y] = (255, 255, 255)
            # Bit 7 是 x=8, Bit 0 是 x=15
            for bit in range(8):
                if (byte_right >> (7 - bit)) & 1:
                    pixels[base_x + 8 + bit, base_y + y] = (255, 255, 255)

    out_name = f"{bin_file}.png"
    img.save(out_name)
    print(f"[+] 渲染完成: {out_name}")

if __name__ == "__main__":
    render_font_strict("DEV_custom_font.bin", OFFSET_ADJUST)
    # render_font_strict("font_alpha.bin", OFFSET_ADJUST)
    # render_font_strict("font_suuji.bin", OFFSET_ADJUST)
    # render_font_strict("font_kanji.bin", OFFSET_ADJUST)
    # render_font_strict("hijack_font.bin", OFFSET_ADJUST)