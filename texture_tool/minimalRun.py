import frida
import sys
import os
import time
import struct
import hashlib
import glob
from PIL import Image

# ================= 配置 =================
PROCESS_NAME = "moon.exe"
MOD_DIR = "runtime_mods"
JS_FILE = "src/minimal_runtime.js"
TARGET_SCENES = ["maou", "load"]

# ================= 图像处理逻辑 =================

def psx_color_to_rgb(val):
    r = (val & 0x1F) << 3
    g = ((val >> 5) & 0x1F) << 3
    b = ((val >> 10) & 0x1F) << 3
    return (r, g, b)

def load_clut_as_rgb_list(clut_path):
    with open(clut_path, "rb") as f:
        data = f.read()
    palette = []
    count = len(data) // 2
    for i in range(count):
        val = struct.unpack('<H', data[i*2 : i*2+2])[0]
        palette.append(psx_color_to_rgb(val))
    return palette

def get_closest_color_index(target_rgb, palette_rgb_list):
    if len(target_rgb) == 4 and target_rgb[3] < 128:
        return 0
    r, g, b = target_rgb[:3]
    best_idx = 0
    min_dist = float('inf')
    # 简单的欧氏距离颜色匹配
    for idx, (pr, pg, pb) in enumerate(palette_rgb_list):
        dist = (r - pr)**2 + (g - pg)**2 + (b - pb)**2
        if dist < min_dist:
            min_dist = dist
            best_idx = idx
            if dist == 0: break
    return best_idx

def pack_image(img_path, clut_path):
    """读取 PNG 和 CLUT，打包成游戏需要的 bytes"""
    img = Image.open(img_path).convert("RGBA")
    palette = load_clut_as_rgb_list(clut_path)
    width, height = img.size
    pixels = list(img.getdata())

    # 简单判断是否为 8bpp (256色) 还是 4bpp (16色)
    is_8bpp = len(palette) > 16 or width == 128

    mapped_indices = []
    color_cache = {}
    search_palette = palette if is_8bpp else palette[:16]

    for p in pixels:
        if p in color_cache:
            mapped_indices.append(color_cache[p])
        else:
            idx = get_closest_color_index(p, search_palette)
            color_cache[p] = idx
            mapped_indices.append(idx)

    if is_8bpp:
        return bytes(mapped_indices)
    else:
        packed = bytearray()
        for i in range(0, len(mapped_indices), 2):
            p0 = mapped_indices[i] & 0x0F
            p1 = mapped_indices[i+1] & 0x0F if i+1 < len(mapped_indices) else 0
            packed.append((p1 << 4) | p0)
        return bytes(packed)

def compute_md5(file_path):
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

# ================= 主逻辑 =================

def load_mods():
    replacements = {}

    if not os.path.exists(MOD_DIR):
        print(f"[!] Folder '{MOD_DIR}' not found. Please create it and put files inside.")
        return {}

    png_files = glob.glob(os.path.join(MOD_DIR, "**", "*.png"), recursive=True)
    print(f"[*] Scanning '{MOD_DIR}' for valid triplets (png + bin + clut)...")

    for png_path in png_files:
        png_dir = os.path.dirname(png_path)
        base_name = os.path.splitext(os.path.basename(png_path))[0]

        parts = base_name.split("_")
        scene = parts[0]; raw_suffix = parts[1]; clut_suffix = parts[2]
        # 寻找对应的 .bin (原始纹理) 和 .clut (原始色板)
        # 支持 .clut 或 .clut.bin 命名

        raw_path = os.path.join(png_dir, f"{scene}_{raw_suffix}.bin")
        clut_path = os.path.join(png_dir, f"{scene}_{clut_suffix}.bin")

        if os.path.exists(raw_path) and os.path.exists(clut_path):
            try:
                original_md5 = compute_md5(raw_path)
                packed_data = pack_image(png_path, clut_path)
                replacements[original_md5] = list(packed_data)

                print(f"[+] Loaded: {base_name}")
                print(f"    MD5: {original_md5[:8]}... | Size: {len(packed_data)} bytes")
            except Exception as e:
                print(f"[!] Failed to pack {base_name}: {e}")
        else:
            print(f"[-] Skipped {base_name}: Missing .bin({raw_path}) or .clut({clut_path}) file")

    return replacements

def main():
    mods = load_mods()
    if not mods:
        print("[*] No mods loaded. Waiting for process anyway...")

    if not os.path.exists(JS_FILE):
        print(f"[!] {JS_FILE} not found!")
        return
    with open(JS_FILE, "r", encoding="utf-8") as f:
        js_code = f.read()

    print(f"[*] Waiting for {PROCESS_NAME}...")
    session = None
    while session is None:
        try:
            session = frida.attach(PROCESS_NAME)
        except:
            time.sleep(1)

    print("[*] Attached. Loading script...")
    script = session.create_script(js_code)
    script.load()

    payload = {
        "mods": mods,
        "target_scenes": TARGET_SCENES
    }

    print(f"[*] Sending {len(mods)} replacement rules to Frida...")
    script.post({"type": "init_config", "payload": payload})

    print("[*] Hook active. Press Ctrl+C to exit.")
    try:
        sys.stdin.read()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()