import os

# FIXME: 这个脚本问题蛮大的，它读了第一个HTBL后就拉取了之后的所有，因此跳过了message_en.bin

# ================= 配置 =================
DLL_NAME = "../moon_Data/Plugins/x86_64/dllmoon.dll"
OUTPUT_BIN = "message_jp.bin"
MAGIC_HEADER = b"HTBL"
# =======================================

def extract_chunk():
    if not os.path.exists(DLL_NAME):
        print(f"[!] 错误: 找不到文件 {DLL_NAME}，请确保脚本和DLL在同一目录下。")
        return

    print(f"[*] 正在读取 {DLL_NAME} ...")
    with open(DLL_NAME, "rb") as f:
        content = f.read()
    offset = content.find(MAGIC_HEADER)

    if offset == -1:
        print("[!] 错误: 在 DLL 中未找到 'HTBL' 数据块。")
        return

    print(f"[+] 找到 HTBL 头部，文件物理偏移: {hex(offset)}")

    extracted_data = content[offset:]
    with open(OUTPUT_BIN, "wb") as out:
        out.write(extracted_data)

    print(f"[+] 提取成功！已保存为 {OUTPUT_BIN}")
    print(f"    大小: {len(extracted_data)} bytes")

if __name__ == "__main__":
    extract_chunk()