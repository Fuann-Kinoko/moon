from tkinter import filedialog
from typing import cast
import frida
import sys
import struct
import os
import time
import glob
import math
import hashlib
import json
import threading
import shutil
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageOps

# ================= 配置 =================
PROCESS_NAME = "moon.exe"
JS_FILE = os.path.join(os.path.dirname(__file__), "dist", "hook.bundle.js")

BASE_DIR = "textures"
DIRS = [
    os.path.join(BASE_DIR, "clut_dump"),
    os.path.join(BASE_DIR, "raw_dump"),
    os.path.join(BASE_DIR, "previews"),
    os.path.join(BASE_DIR, "mod"),
    os.path.join(BASE_DIR, "trash")
]
for d in DIRS:
    if not os.path.exists(d):
        os.makedirs(d, exist_ok=True)

CONFIG_FILE = os.path.join(BASE_DIR, "map_config.json")
TRASH_DIR = os.path.join(BASE_DIR, "trash")

# ================= 全局状态管理 =================

class StateManager:
    def __init__(self):
        self.script: frida.core.Script
        self.seen_hashes = {}
        self.clut_registry = {}
        self.confirmed_map = {}
        self.replacements = {}  # MD5 -> 压缩纹理数据
        self.processed_combinations = set()

        # 纹理反向映射：scene_tex_key -> MD5 (用于调试和UI)
        self.texture_md5_map = {}

        # 已确认的 Hash 映射
        self.approved_hashes = {}
        self.file_hash_cache = {}

        # 撤销栈
        self.undo_stack = []

        # Mod 图片路径注册表
        self.mod_registry = {}

        self.load_config()
        self.rebuild_registry_from_files()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.confirmed_map = data.get("confirmed_map", {})
                    self.clut_registry = data.get("clut_registry", {})
                    self.approved_hashes = data.get("approved_hashes", {})
                    self.mod_registry = data.get("mod_registry", {})
                    self.texture_md5_map = data.get("texture_md5_map", {})
            except Exception as e:
                print(f"[Config] Load error: {e}")

    def save_config(self):
        data = {
            "confirmed_map": self.confirmed_map,
            "clut_registry": self.clut_registry,
            "approved_hashes": self.approved_hashes,
            "mod_registry": self.mod_registry,
            "texture_md5_map": self.texture_md5_map,
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def compute_md5(self, data):
        """计算数据的 MD5 哈希"""
        return hashlib.md5(data).hexdigest()

    def get_file_hash(self, path):
        """获取文件哈希（带缓存）"""
        if path in self.file_hash_cache:
            return self.file_hash_cache[path]
        if not os.path.exists(path):
            return None
        try:
            with open(path, "rb") as f:
                data = f.read()
                md5 = self.compute_md5(data)
            self.file_hash_cache[path] = md5
            return md5
        except Exception as e:
            print(f"[Error] Failed to hash {path}: {e}")
            return None

    def register_clut(self, scene, idx, data):
        """注册 CLUT 数据"""
        logical_key = f"{scene}_clut{idx:02d}"
        md5 = self.compute_md5(data)
        physical_path = ""

        if md5 in self.seen_hashes:
            physical_path = self.seen_hashes[md5]
        else:
            fname = f"{scene}_clut{idx:02d}.bin"
            physical_path = os.path.join(BASE_DIR, "clut_dump", fname)
            try:
                with open(physical_path, "wb") as f:
                    f.write(data)
                self.seen_hashes[md5] = physical_path
                print(f"[Dump] Saved new CLUT: {fname}")
            except Exception as e:
                print(f"[Error] Failed to save CLUT: {e}")
                return

        self.clut_registry[logical_key] = physical_path
        self.save_config()

    def register_texture(self, scene, idx, data, md5_hash=None):
        """注册纹理数据，并计算/存储 MD5"""
        fname = f"{scene}_tex{idx:02d}.bin"
        tex_key = f"{scene}_tex{idx:02d}"
        # 只有 MD5 相同才视为相同纹理
        if (tex_key in self.texture_md5_map) and (md5_hash is not None) and (self.texture_md5_map[tex_key] == md5_hash):
            print(f"[Skip] Texture {fname} (MD5: {md5_hash[:8]}...) already exists");
            return

        if md5_hash is None:
            md5_hash = self.compute_md5(data)
        physical_path = os.path.join(BASE_DIR, "raw_dump", fname)

        # 存储纹理 MD5 映射
        self.texture_md5_map[tex_key] = md5_hash

        # 保存原始纹理文件
        try:
            with open(physical_path, "wb") as f:
                f.write(data)
            print(f"[Dump] RAW: {fname} (MD5: {md5_hash[:8]}...)")
        except Exception as e:
            print(f"[Error] Failed to save texture: {e}")

        # 检查是否有匹配的 approved_hashes
        if md5_hash in self.approved_hashes:
            target_clut_hash = self.approved_hashes[md5_hash]

            # 在当前场景的所有 CLUT 中查找匹配的
            for c_key, c_path in self.clut_registry.items():
                if not c_key.startswith(scene + "_"):
                    continue

                c_hash = self.get_file_hash(c_path)
                if c_hash == target_clut_hash:
                    clut_suffix = c_key.split("clut")[-1]
                    if self.confirmed_map.get(tex_key) != clut_suffix:
                        print(f"[Auto] Auto-locking {tex_key} -> CLUT {clut_suffix} (via MD5 match)")
                        self.set_confirmed(tex_key, clut_suffix, auto=True)
                    break

    def get_physical_id(self, scene, logical_id_suffix):
        """获取物理 ID"""
        logical_key = f"{scene}_clut{logical_id_suffix}"
        if logical_key in self.clut_registry:
            path = self.clut_registry[logical_key]
            try:
                base = os.path.basename(path)
                return base.replace(".bin", "").split("clut")[-1]
            except:
                return "??"
        return logical_id_suffix

    def set_confirmed(self, tex_key, clut_suffix, rejected_files=None, auto=False):
        """确认纹理使用的 CLUT"""
        if rejected_files is None:
            rejected_files = []

        if self.confirmed_map.get(tex_key) == clut_suffix and not auto:
            return

        # 记录 Hash 对应关系
        try:
            scene, tex_part = tex_key.split("_tex")
            tex_fname = f"{tex_key}.bin"
            tex_path = os.path.join(BASE_DIR, "raw_dump", tex_fname)

            clut_logical_key = f"{scene}_clut{clut_suffix}"
            clut_path = self.clut_registry.get(clut_logical_key)

            if tex_path and clut_path:
                tex_md5 = self.get_file_hash(tex_path)
                clut_md5 = self.get_file_hash(clut_path)
                if tex_md5 and clut_md5:
                    self.approved_hashes[tex_md5] = clut_md5
        except Exception as e:
            print(f"[Error] Failed to map hash: {e}")

        # 记录撤销信息
        prev_val = self.confirmed_map.get(tex_key, None)
        moved_records = []

        for f_path in rejected_files:
            fname = os.path.basename(f_path)
            dest = os.path.join(TRASH_DIR, fname)
            try:
                shutil.move(f_path, dest)
                moved_records.append((dest, f_path))
            except Exception as e:
                print(f"[Error] Move to trash failed: {e}")

        self.undo_stack.append({
            'tex': tex_key,
            'prev_val': prev_val,
            'moved_files': moved_records
        })

        self.confirmed_map[tex_key] = clut_suffix
        self.save_config()
        print(f"[Config] Locked: {tex_key} -> CLUT {clut_suffix}")

        self.reload_mods()

    def reset_confirmation(self, tex_key):
        """重置纹理确认状态"""
        if tex_key in self.confirmed_map:
            del self.confirmed_map[tex_key]
            self.save_config()
            print(f"[Config] Reset: {tex_key}")

        # 从回收站恢复文件
        trash_pattern = os.path.join(TRASH_DIR, f"{tex_key}_VS_*.png")
        restored_count = 0
        for f in glob.glob(trash_pattern):
            try:
                fname = os.path.basename(f)
                dest = os.path.join(BASE_DIR, "previews", fname)
                if not os.path.exists(dest):
                    shutil.move(f, dest)
                    restored_count += 1
            except:
                pass

        # 清除处理缓存
        keys_to_remove = [k for k in self.processed_combinations
                         if k.startswith(tex_key + "_VS_")]
        for k in keys_to_remove:
            self.processed_combinations.remove(k)

        print(f"[Reset] Restored {restored_count} files, cleared cache for {tex_key}.")

    def perform_undo(self):
        """执行撤销操作"""
        if not self.undo_stack:
            print("[Undo] Nothing to undo.")
            return None

        record = self.undo_stack.pop()
        tex_key = record['tex']
        prev_val = record['prev_val']
        moved_files = record['moved_files']

        # 恢复文件
        for trash_path, original_path in moved_files:
            if os.path.exists(trash_path):
                try:
                    shutil.move(trash_path, original_path)
                except:
                    pass

        # 恢复配置
        if prev_val is None:
            if tex_key in self.confirmed_map:
                del self.confirmed_map[tex_key]
        else:
            self.confirmed_map[tex_key] = prev_val

        self.save_config()
        print(f"[Undo] Reverted {tex_key}")
        return tex_key

    def register_mod_image(self, tex_key, image_path):
        """注册 Mod 图片"""
        self.mod_registry[tex_key] = image_path
        self.save_config()
        self.reload_mods()

    def unregister_mod_image(self, tex_key):
        """取消注册 Mod 图片"""
        if tex_key in self.mod_registry:
            del self.mod_registry[tex_key]
            self.save_config()
            self.reload_mods()

    def reload_mods(self):
        """重新加载所有 Mod 图片并发送到 Frida"""
        if not hasattr(self, 'script') or self.script is None:
            print("[Mod] Script not ready, skipping mod reload")
            return

        new_replacements = {}

        # 处理所有 Mod 图片
        for tex_key, mod_path in self.mod_registry.items():
            if not os.path.exists(mod_path):
                print(f"[Mod] File not found: {mod_path}")
                continue

            # 检查是否已确认 CLUT
            clut_suffix = self.confirmed_map.get(tex_key)
            if not clut_suffix:
                print(f"[Mod] {tex_key} has no confirmed CLUT, skipping")
                continue

            # 查找 CLUT 文件
            scene = tex_key.split("_")[0]
            clut_logical_key = f"{scene}_clut{clut_suffix}"
            clut_path = self.clut_registry.get(clut_logical_key)

            if not clut_path or not os.path.exists(clut_path):
                print(f"[Mod] CLUT not found for {tex_key}: {clut_logical_key}")
                continue

            try:
                print(f"mod 使用 CLUT {clut_path} - {tex_key} - {mod_path}")
                bin_data = pack_image_smart(mod_path, clut_path)
                mod_md5 = self.compute_md5(bin_data)
                original_md5 = self.texture_md5_map.get(tex_key)
                if original_md5:
                    # 存储映射：原始纹理 MD5 -> 压缩后的数据
                    new_replacements[original_md5] = list(bin_data)
                    print(f"[Mod] Mapped {tex_key}: {original_md5[:8]}... -> mod ({mod_md5[:8]}...)")
                else:
                    print(f"[Mod] Warning: No original MD5 found for {tex_key}")

            except Exception as e:
                print(f"[Mod] Failed to pack {tex_key}: {e}")

        if new_replacements:
            try:
                self.script.post({"type": "update_mods", "payload": new_replacements})
                self.replacements = new_replacements
                print(f"[Mod] Sent {len(new_replacements)} mods to Frida")
            except Exception as e:
                print(f"[Error] Failed to send mods to Frida: {e}")

    def rebuild_registry_from_files(self):
        """从文件重建注册表"""
        existing_cluts = glob.glob(os.path.join(BASE_DIR, "clut_dump/*.bin"))
        for p in existing_cluts:
            try:
                with open(p, "rb") as f:
                    data = f.read()
                    md5 = self.compute_md5(data)
                    self.seen_hashes[md5] = p
                    fname = os.path.basename(p).replace(".bin", "")
                    if fname not in self.clut_registry:
                        self.clut_registry[fname] = p
            except Exception as e:
                print(f"[Error] Failed to load CLUT {p}: {e}")

state = StateManager()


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
    for idx, (pr, pg, pb) in enumerate(palette_rgb_list):
        dist = (r - pr)**2 + (g - pg)**2 + (b - pb)**2
        if dist < min_dist:
            min_dist = dist
            best_idx = idx
            if dist == 0:
                break
    return best_idx

def pack_image_smart(img_path, clut_path):
    """将图片压缩为游戏格式"""
    img = Image.open(img_path).convert("RGBA")
    palette = load_clut_as_rgb_list(clut_path)
    width, height = img.size
    pixels = list(img.getdata())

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


def generate_previews():
    """生成纹理预览图"""
    raw_files = glob.glob(os.path.join(BASE_DIR, "raw_dump/*.bin"))
    logical_cluts = state.clut_registry

    scenes = set()
    for f in raw_files:
        scenes.add(os.path.basename(f).split('_')[0])

    for scene in scenes:
        texs = sorted([f for f in raw_files
                      if os.path.basename(f).startswith(scene + "_")])

        scene_clut_keys = sorted([k for k in logical_cluts.keys()
                                 if k.startswith(scene + "_")])

        for t_path in texs:
            t_name = os.path.basename(t_path).replace(".bin", "")
            tex_key = "_".join(t_name.split("_")[0:2])

            # 检查是否有自动匹配
            if tex_key not in state.confirmed_map:
                current_tex_hash = state.get_file_hash(t_path)
                if current_tex_hash in state.approved_hashes:
                    target_clut_hash = state.approved_hashes[current_tex_hash]

                    for c_key in scene_clut_keys:
                        c_phys_path = logical_cluts[c_key]
                        c_hash = state.get_file_hash(c_phys_path)
                        if c_hash == target_clut_hash:
                            found_match_suffix = c_key.split("clut")[-1]
                            state.set_confirmed(tex_key, found_match_suffix, auto=True)
                            break

            target_clut_suffix = state.confirmed_map.get(tex_key)

            for c_key in scene_clut_keys:
                physical_path = logical_cluts[c_key]
                c_suffix = c_key.split("clut")[-1]

                if target_clut_suffix:
                    if target_clut_suffix != c_suffix:
                        continue

                save_name = f"{t_name}_VS_{c_suffix}"
                if save_name in state.processed_combinations:
                    continue
                if not os.path.exists(physical_path):
                    continue

                try:
                    with open(t_path, "rb") as f:
                        tex_data = f.read()
                    with open(physical_path, "rb") as f:
                        clut_data = f.read()

                    is_8bpp = len(clut_data) >= 512
                    width = 128 if is_8bpp else 256
                    height = len(tex_data) * (1 if is_8bpp else 2) // width

                    if height == 0:
                        continue

                    if is_8bpp:
                        pixel_bytes = tex_data
                    else:
                        unpacked = bytearray()
                        for b in tex_data:
                            unpacked.append(b & 0x0F)
                            unpacked.append((b >> 4) & 0x0F)
                        pixel_bytes = bytes(unpacked)

                    img = Image.frombytes('P', (width, height), pixel_bytes)
                    pal_list = []
                    count = len(clut_data) // 2
                    for i in range(min(count, 256)):
                        val = struct.unpack('<H', clut_data[i*2 : i*2+2])[0]
                        r, g, b = psx_color_to_rgb(val)
                        pal_list.extend([r, g, b])

                    while len(pal_list) < 768:
                        pal_list.extend([0, 0, 0])

                    img.putpalette(pal_list)
                    out_path = os.path.join(BASE_DIR, f"previews/{save_name}.png")
                    img.save(out_path)
                    state.processed_combinations.add(save_name)

                except Exception as e:
                    print(f"[Error] Failed to generate preview {save_name}: {e}")


def on_message(message, data):
    """处理 Frida 消息"""
    if message['type'] == 'send':
        payload = message['payload']
        scene = payload['scene']
        idx = payload['idx']

        if payload['type'] == 'clut':
            state.register_clut(scene, idx, data)
        elif payload['type'] == 'raw':
            md5_hash = payload.get('md5')
            state.register_texture(scene, idx, data, md5_hash)

        generate_previews()

def worker_thread():
    print("[*] Checking if JS file exists...")
    if not os.path.exists(JS_FILE):
        print(f"[!] JS file not found: {JS_FILE}")
        print("[!] Please run 'npm install && npm run build' first")
        return

    print("[*] Reading JS file...")
    try:
        with open(JS_FILE, "r", encoding="utf-8") as f:
            js_code = f.read()
    except Exception as e:
        print(f"[!] Failed to read JS file: {e}")
        return

    print("[*] Hooking process...")
    max_retries = 5
    retry_count = 0

    while retry_count < max_retries:
        try:
            print(f"[*] Attempt {retry_count + 1}/{max_retries}...")
            session = frida.attach(PROCESS_NAME)
            script = session.create_script(js_code)
            script.on("message", on_message)
            script.load()

            state.script = script

            print("[*] Hook Success.")

            state.reload_mods()

            while True:
                time.sleep(1)

        except frida.ProcessNotFoundError:
            print(f"[!] Process {PROCESS_NAME} not found. Retrying in 3 seconds...")
            retry_count += 1
            time.sleep(3)
        except Exception as e:
            print(f"[!] Hook Failed: {e}")
            retry_count += 1
            time.sleep(3)

    print("[!] Max retries reached. Giving up.")


class ModPanel(ttk.Frame):
    def __init__(self, master, app_ref):
        super().__init__(master, padding=10, relief="sunken")
        self.app = app_ref
        self.current_tex_key = None

        # 标题
        self.lbl_title = tk.Label(self, text="MOD 编辑器", font=("Arial", 12, "bold"))
        self.lbl_title.pack(pady=(0, 10))

        # 图片区域容器
        self.canvas_size = 256
        self.canvas = tk.Canvas(self, width=self.canvas_size, height=self.canvas_size, bg="#e0e0e0", highlightthickness=1)
        self.canvas.pack(pady=10)

        # 绑定点击事件 (上传)
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # 状态标签
        self.lbl_status = tk.Label(self, text="未选中 Texture", fg="gray", wraplength=200)
        self.lbl_status.pack(pady=10)

        # 按钮容器
        self.btn_frame = ttk.Frame(self)
        self.btn_frame.pack(fill=tk.X, pady=10)

        self.btn_cancel = ttk.Button(self.btn_frame, text="移除 Mod (X)", command=self.remove_mod, state="disabled")
        self.btn_cancel.pack(side=tk.BOTTOM, fill=tk.X)

        self.image_ref = None # 防止垃圾回收

    def update_view(self, tex_key):
        self.current_tex_key = tex_key

        # 1. 检查是否有 Mod 图片
        mod_path = state.mod_registry.get(tex_key)
        # 2. 检查 CLUT 状态
        clut_suffix = state.confirmed_map.get(tex_key)

        self.canvas.delete("all")
        self.image_ref = None

        if not tex_key:
            self.lbl_status.config(text="请在左侧选择一个 Texture")
            self.btn_cancel.config(state="disabled")
            return

        # 状态判断
        has_clut = (clut_suffix is not None)
        has_mod = (mod_path is not None and os.path.exists(mod_path))

        if has_mod:
            try:
                # 强转mod_path为str类型
                pil_img = Image.open(cast(str, mod_path)).convert("RGBA")
                # 如果没有 CLUT，或者被 Reset 了，显示灰色
                if not has_clut:
                    pil_img = ImageOps.grayscale(pil_img)
                    self.lbl_status.config(text="Mod 已挂起\n需先在左侧确认正确的 CLUT", fg="orange")
                else:
                    self.lbl_status.config(text="Mod 已激活\n将会注入游戏中", fg="green")

                # 缩放显示
                pil_img.thumbnail((self.canvas_size, self.canvas_size))
                tk_img = ImageTk.PhotoImage(pil_img)
                self.image_ref = tk_img

                # 居中绘制
                x = (self.canvas_size - tk_img.width()) // 2
                y = (self.canvas_size - tk_img.height()) // 2
                self.canvas.create_image(x, y, image=tk_img, anchor="nw")

                self.btn_cancel.config(state="normal")
            except Exception as e:
                self.canvas.create_text(128, 128, text="图片加载失败", fill="red")
        else:
            # 没有 Mod
            if has_clut:
                self.draw_plus_sign(active=True)
                self.lbl_status.config(text="点击上方 + 号\n上传替换图片", fg="black")
            else:
                self.draw_plus_sign(active=False)
                self.lbl_status.config(text="不可用\n请先确认 CLUT", fg="gray")

            self.btn_cancel.config(state="disabled")

    def draw_plus_sign(self, active=True):
        color = "#888888" if active else "#cccccc"
        w, h = self.canvas_size, self.canvas_size
        # 绘制虚线框
        self.canvas.create_rectangle(10, 10, w-10, h-10, outline=color, width=2, dash=(5, 5))
        # 绘制 +
        cx, cy = w//2, h//2
        size = 40
        self.canvas.create_line(cx, cy-size, cx, cy+size, fill=color, width=4)
        self.canvas.create_line(cx-size, cy, cx+size, cy, fill=color, width=4)

    def on_canvas_click(self, event):
        if not self.current_tex_key: return

        # 如果还没确认 CLUT，禁止上传
        if self.current_tex_key not in state.confirmed_map:
            return

        file_path = filedialog.askopenfilename(
            title="选择替换图片",
            filetypes=[("PNG Images", "*.png"), ("All Files", "*.*")]
        )
        if file_path:
            # 复制图片到 mod 文件夹，规范命名，防止源文件移动后失效
            logc_clut_suffix = state.confirmed_map[self.current_tex_key];
            phys_clut_id = state.get_physical_id(self.current_tex_key.split("_")[0], logc_clut_suffix)
            print("上传时，已选中的CLUT是：", self.current_tex_key, phys_clut_id)
            dest_name = f"{self.current_tex_key}_clut{phys_clut_id}.png"
            print(f"上传时，dest_name = {dest_name}")
            dest_path = os.path.join(BASE_DIR, "mod", dest_name)
            try:
                shutil.copy(file_path, dest_path)
                state.register_mod_image(self.current_tex_key, dest_path)
                self.update_view(self.current_tex_key)
            except Exception as e:
                print(f"[Err] Failed to copy mod image: {e}")

    def remove_mod(self):
        if self.current_tex_key:
            state.unregister_mod_image(self.current_tex_key)
            self.update_view(self.current_tex_key)


class PreviewApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Moon Texture Selector v4 (Undo/Keys/Labels)")
        self.geometry("1200x800")

        self.main_paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True)

        self.left_group = ttk.PanedWindow(self.main_paned, orient=tk.HORIZONTAL)
        self.main_paned.add(self.left_group, weight=2) # 默认占满

        self.list_frame = ttk.Frame(self.left_group, width=200)
        self.list_box = tk.Listbox(self.list_frame, exportselection=False) # exportselection=False 防止失去焦点
        self.list_box.pack(fill=tk.BOTH, expand=True)
        self.list_box.bind("<<ListboxSelect>>", self.on_select_texture)
        self.left_group.add(self.list_frame)

        self.canvas_frame = ttk.Frame(self.left_group)
        self.canvas = tk.Canvas(self.canvas_frame)
        self.scrollbar = ttk.Scrollbar(self.canvas_frame, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas)

        self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.left_group.add(self.canvas_frame)

        self.mod_panel = ModPanel(self.main_paned, self)
        self.is_mod_panel_open = False

        self.btn_frame = ttk.Frame(self.list_frame)
        self.btn_frame.pack(fill=tk.X)

        self.btn_refresh = ttk.Button(self.btn_frame, text="刷新 (F5)", command=self.refresh_list)
        self.btn_refresh.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.btn_reset = ttk.Button(self.btn_frame, text="重置 (R)", command=self.reset_current_selection)
        self.btn_reset.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.btn_undo = ttk.Button(self.btn_frame, text="撤销 (Ctrl+Z)", command=self.undo_last_action)
        self.btn_undo.pack(side=tk.RIGHT, fill=tk.X, expand=True)

        self.btn_toggle_mod = ttk.Button(self.btn_frame, text="MOD 面板 >>", command=self.toggle_mod_panel)
        self.btn_toggle_mod.pack(side=tk.TOP, fill=tk.X, pady=(10, 0))

        self.image_refs = []
        self.current_tex_prefix = None
        self.refresh_list()

        # 快捷键绑定
        self.bind("<Control-z>", lambda e: self.undo_last_action())
        self.bind("<F5>", lambda e: self.refresh_list())
        self.bind("r", lambda e: self.reset_current_selection())
        self.bind("<Tab>", self.select_next)
        self.bind("<Shift-Tab>", self.select_prev)

        self.refresh_list()

    def select_next(self, event):
        """选中下一个"""
        size = self.list_box.size()
        if size == 0: return "break"

        curr = self.list_box.curselection()
        if not curr:
            next_idx = 0
        else:
            next_idx = (curr[0] + 1) % size

        self.list_box.selection_clear(0, tk.END)
        self.list_box.selection_set(next_idx)
        self.list_box.activate(next_idx)
        self.list_box.see(next_idx)
        self.on_select_texture(None)
        return "break"

    def select_prev(self, event):
        """选中上一个"""
        size = self.list_box.size()
        if size == 0: return "break"

        curr = self.list_box.curselection()
        if not curr:
            prev_idx = size - 1
        else:
            prev_idx = (curr[0] - 1) % size

        self.list_box.selection_clear(0, tk.END)
        self.list_box.selection_set(prev_idx)
        self.list_box.activate(prev_idx)
        self.list_box.see(prev_idx)
        self.on_select_texture(None)
        return "break"

    def toggle_mod_panel(self):
        if self.is_mod_panel_open:
            # 关闭
            self.main_paned.forget(self.mod_panel)
            self.btn_toggle_mod.config(text="MOD 面板 >>")
            self.is_mod_panel_open = False
        else:
            # 打开
            self.main_paned.add(self.mod_panel, weight=1)
            self.btn_toggle_mod.config(text="<< 收起面板")
            self.is_mod_panel_open = True

            # 刷新 Mod 面板显示
            if self.current_tex_prefix:
                self.mod_panel.update_view(self.current_tex_prefix)

    def undo_last_action(self):
        """撤销"""
        tex_key = state.perform_undo()
        if tex_key:
            self.refresh_list()
            self.select_item_by_text(tex_key)

    def select_item_by_text(self, tex_key_part):
        """辅助：根据文本内容选中列表项"""
        size = self.list_box.size()
        for i in range(size):
            text = self.list_box.get(i)
            if tex_key_part in text:
                self.list_box.selection_clear(0, tk.END)
                self.list_box.selection_set(i)
                self.list_box.see(i)
                self.on_select_texture(None)
                break

    def reset_current_selection(self):
        """新增：重置当前选中的条目"""
        if not self.current_tex_prefix: return

        state.reset_confirmation(self.current_tex_prefix)
        generate_previews()
        self.refresh_list()
        self.select_item_by_text(self.current_tex_prefix)
        if self.is_mod_panel_open:
            self.mod_panel.update_view(self.current_tex_prefix)

    def refresh_list(self):
            current_y = self.list_box.yview()
            current_sel = self.list_box.curselection()
            saved_index = current_sel[0] if current_sel else None

            previews = glob.glob(os.path.join(BASE_DIR, "previews/*.png"))
            unique_texs = set()
            for p in previews:
                name = os.path.basename(p)
                parts = name.split("_VS_")
                if len(parts) == 2:
                    unique_texs.add(parts[0])

            self.list_box.delete(0, tk.END)
            for t in sorted(list(unique_texs)):
                display = t
                if t in state.confirmed_map:
                    display = f"✅ {t} -> {state.confirmed_map[t]}"
                self.list_box.insert(tk.END, display)

            self.list_box.yview_moveto(current_y[0])

            if saved_index is not None:
                if saved_index < self.list_box.size():
                    self.list_box.selection_clear(0, tk.END)
                    self.list_box.selection_set(saved_index)
                    self.list_box.activate(saved_index)
                else:
                    self.list_box.selection_set(tk.END)
                    self.list_box.activate(tk.END)

    def on_select_texture(self, event):
        sel = self.list_box.curselection()
        if not sel: return
        text = self.list_box.get(sel[0])
        real_tex_id = text.split(" ")[1] if "✅" in text else text
        self.current_tex_prefix = real_tex_id

        if self.is_mod_panel_open:
            self.mod_panel.update_view(real_tex_id)

        scene_name = real_tex_id.split('_')[0]

        for widget in self.scrollable_frame.winfo_children(): widget.destroy()
        self.image_refs = []

        pattern = os.path.join(BASE_DIR, f"previews/{real_tex_id}_VS_*.png")
        files = sorted(glob.glob(pattern))

        row, col = 0, 0
        for f in files:
            clut_suffix = f.replace(".png", "").split("_VS_")[-1]

            phys_id = state.get_physical_id(scene_name, clut_suffix)

            try:
                pil_img = Image.open(f)
                pil_img = pil_img.resize((pil_img.width * 2, pil_img.height * 2), Image.Resampling.NEAREST)
                tk_img = ImageTk.PhotoImage(pil_img)
                self.image_refs.append(tk_img)

                frame = ttk.Frame(self.scrollable_frame, borderwidth=2, relief="groove")
                frame.grid(row=row, column=col, padx=5, pady=5)

                lbl_img = tk.Label(frame, image=tk_img)
                lbl_img.pack()

                lbl_text = tk.Label(frame, text=f"Logic: {clut_suffix}", font=("Arial", 10, "bold"))
                lbl_text.pack()

                if phys_id != clut_suffix:
                    lbl_phys = tk.Label(frame, text=f"(Phys: {phys_id})", font=("Arial", 8), fg="gray")
                    lbl_phys.pack()

                btn = ttk.Button(frame, text="确认使用", command=lambda cs=clut_suffix, path=f: self.confirm_clut(cs, path))
                btn.pack()

                col += 1
                if col > 2:
                    col = 0
                    row += 1
            except: pass

    def confirm_clut(self, clut_suffix, correct_path):
        if not self.current_tex_prefix: return
        print(f"[GUI] Confirmed {self.current_tex_prefix} uses CLUT {clut_suffix}")

        pattern = os.path.join(BASE_DIR, f"previews/{self.current_tex_prefix}_VS_*.png")
        all_files = glob.glob(pattern)
        rejected = []
        for f in all_files:
            if os.path.abspath(f) != os.path.abspath(correct_path):
                rejected.append(f)

        state.set_confirmed(self.current_tex_prefix, clut_suffix, rejected)

        self.refresh_list()

        self.select_item_by_text(self.current_tex_prefix)
        if self.is_mod_panel_open:
            self.mod_panel.update_view(self.current_tex_prefix)
        # for widget in self.scrollable_frame.winfo_children(): widget.destroy() # FIXME: 保留吗

# ================= 启动 =================

if __name__ == "__main__":
    print("[*] Starting Moon Texture Tool v5")
    print("    - Using MD5 hashes for texture matching")
    print("    - Separate JS file with crypto-js for MD5")
    print("    - Run 'npm run build' to compile JS if needed")

    if not os.path.exists(JS_FILE):
        print("[!] WARNING: Compiled JS file not found.")
        print("[!] Please run: npm install && npm run build")
        response = input("[?] Do you want to try building now? (y/n): ")
        if response.lower() == 'y':
            import subprocess
            try:
                print("[*] Running npm install...")
                subprocess.run(["npm", "install"], check=True, cwd=os.path.dirname(__file__))
                print("[*] Running npm run build...")
                subprocess.run(["npm", "run", "build"], check=True, cwd=os.path.dirname(__file__))
            except Exception as e:
                print(f"[!] Build failed: {e}")
                print("[!] Please install Node.js and run the commands manually")
                sys.exit(1)
        else:
            print("[!] Continuing without JS file (mods will not work)")

    t = threading.Thread(target=worker_thread, daemon=True)
    t.start()

    app = PreviewApp()
    app.mainloop()

    print("[*] Application started")