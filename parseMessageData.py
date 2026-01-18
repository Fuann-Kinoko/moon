import struct
import json
import codecs

# ================= 配置 =================
INPUT_BIN = "message_jp.bin"
OUTPUT_JSON = "dump_result.json"
# =======================================

def read_string_from_blob(blob, offset):
    """
    从二进制块的指定偏移处读取 C-String (以 null 结尾)
    """
    if offset >= len(blob):
        return "<Offset Out of Bounds>"

    end = blob.find(b'\x00', offset)
    if end == -1:
        bytes_str = blob[offset:]
    else:
        bytes_str = blob[offset:end]

    try:
        return bytes_str.decode('utf-8')
    except UnicodeDecodeError:
        try:
            return bytes_str.decode('shift-jis')
        except:
            return f"<Hex: {bytes_str.hex()}>"

def parse_bin():
    print(f"[*] 正在解析 {INPUT_BIN} ...")
    try:
        with open(INPUT_BIN, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        print(f"[!] 错误: 找不到 {INPUT_BIN}，请先运行 step1 提取脚本。")
        return

    if len(data) < 12:
        print("[!] 文件太小，不是有效的 HTBL 数据。")
        return

    magic, count, unk = struct.unpack('<4sII', data[0:12])
    magic_str = magic.decode('ascii')

    if magic_str != "HTBL":
        print(f"[!] 错误: 文件头不是 HTBL，而是 {magic_str}")
        return

    print(f"[+] Header Check OK. Magic: {magic_str}, Count: {count}")

    entries_start = 12
    entry_size = 48
    results = []

    print("[*] 开始解析条目...")

    for i in range(count):
        curr_pos = entries_start + (i * entry_size)
        entry_bytes = data[curr_pos : curr_pos + entry_size]
        ints = struct.unpack('<12I', entry_bytes)

        # ints[8] = Filename Offset
        # ints[9] = Label Offset
        # ints[10] = Text Offset
        off_file = ints[8]
        off_label = ints[9]
        off_text = ints[10]

        str_file = read_string_from_blob(data, off_file)
        str_label = read_string_from_blob(data, off_label)
        str_text = read_string_from_blob(data, off_text)

        entry_data = {
            "id": i,
            "file": str_file,
            "label": str_label,
            "text": str_text,
        }

        results.append(entry_data)

    print(f"[+] 解析完成，共 {len(results)} 条数据。正在保存...")
    with codecs.open(OUTPUT_JSON, 'w', 'utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"[+] 全部完成！请查看 {OUTPUT_JSON}")

if __name__ == "__main__":
    parse_bin()