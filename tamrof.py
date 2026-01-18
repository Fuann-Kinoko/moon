import json
import os
import zipfile
import tkinter as tk
from tkinter import filedialog
import difflib
import sys

class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def select_zip_file(initial_dir="paratranz_downloaded"):
    """弹出文件选择框选择zip文件"""
    root = tk.Tk()
    root.withdraw()

    if not os.path.exists(initial_dir):
        os.makedirs(initial_dir)

    file_path = filedialog.askopenfilename(
        initialdir=initial_dir,
        title="选择ParaTranz导出的ZIP文件",
        filetypes=[("Zip files", "*.zip"), ("All files", "*.*")]
    )
    return file_path

def load_json(path):
    """读取本地JSON文件"""
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def parse_zip_content(zip_path, dev_filename_map):
    """
    解析Zip文件内容并重构为AUTO数据列表
    dev_filename_map: 用于将 'fcat_str' 映射回 'fcat_str.c'
    """
    auto_data = []

    print(f"正在读取: {zip_path}")
    with zipfile.ZipFile(zip_path, 'r') as z:
        for filename in z.namelist():
            if "utf8/" in filename and filename.endswith(".json"):
                with z.open(filename) as f:
                    content = f.read().decode('utf-8')
                    items = json.loads(content)

                    base_name = os.path.basename(filename).replace(".json", "")
                    original_filename = dev_filename_map.get(base_name, base_name + ".c")
                    for item in items:
                        pt_key = item.get('key', '')
                        pt_trans = item.get('translation', '')
                        parts = pt_key.split('__')
                        if len(parts) >= 3:
                            uid = parts[-1]
                            label = parts[-2]
                            entry = {
                                "file": original_filename,
                                "label": label,
                                "id": uid,
                                "text": item.get('original', ''),
                                "translation": pt_trans,
                            }
                            auto_data.append(entry)

    return auto_data

def get_diff_string(str1, str2):
    diff = list(difflib.ndiff([str1], [str2]))
    return f"{Colors.FAIL}- 现有: {str1}{Colors.ENDC}\n{Colors.OKGREEN}+ 云端: {str2}{Colors.ENDC}"

def main():
    dev_file = "DEV_translation.json"
    auto_file = "AUTO_translation.json"

    print(f"正在读取本地文件: {dev_file} ...")
    dev_data = load_json(dev_file)
    if not dev_data:
        print(f"{Colors.FAIL}错误: 无法读取 {dev_file}{Colors.ENDC}")
        return

    dev_map = {}
    dev_filename_map = {}

    for item in dev_data:
        uid = str(item.get('id', ''))
        key = (item['file'], item['label'], uid)
        dev_map[key] = item

        base_name = os.path.splitext(item['file'])[0]
        dev_filename_map[base_name] = item['file']

    zip_path = select_zip_file()
    if not zip_path:
        print("未选择文件，退出。")
        return

    auto_data_list = parse_zip_content(zip_path, dev_filename_map)

    print(f"正在生成 {auto_file} ...")
    with open(auto_file, 'w', encoding='utf-8') as f:
        json.dump(auto_data_list, f, ensure_ascii=False, indent=2)
    print(f"已保存 {len(auto_data_list)} 条记录到 {auto_file}")

    print("\n开始对比合并...")
    print("=" * 60)

    updated_count = 0
    conflict_resolved_count = 0
    skipped_count = 0

    for auto_item in auto_data_list:
        uid = str(auto_item['id'])
        key = (auto_item['file'], auto_item['label'], uid)

        auto_trans = auto_item['translation']

        if not auto_trans:
            continue

        if key in dev_map:
            dev_item = dev_map[key]
            dev_trans = dev_item.get('translation', '')

            # 情况 1: 本地为空，云端有翻译 -> 自动填充
            if not dev_trans:
                dev_item['translation'] = auto_trans
                updated_count += 1

            # 情况 2: 本地有翻译，云端也有，但不一致 -> 冲突处理
            elif dev_trans != auto_trans:
                print("\n" + "-" * 50)
                print(f"{Colors.WARNING}发现冲突:{Colors.ENDC} {auto_item['file']} | {auto_item['label']} | ID:{uid}")
                print(f"原文: {dev_item['text']}")
                print(get_diff_string(dev_trans, auto_trans))

                while True:
                    choice = input(f"{Colors.BOLD}是否使用云端版本覆盖本地? [y/n]: {Colors.ENDC}").lower().strip()
                    if choice == 'y':
                        dev_item['translation'] = auto_trans
                        conflict_resolved_count += 1
                        print(">> 已更新")
                        break
                    elif choice == 'n':
                        skipped_count += 1
                        print(">> 保持原样")
                        break
        else:
            print(f"{Colors.WARNING}警告: 云端存在本地DEV中没有的条目: {key}，已跳过。{Colors.ENDC}")

    print("\n" + "=" * 60)
    print(f"处理完成。")
    print(f"自动填补: {updated_count} 条")
    print(f"手动更新: {conflict_resolved_count} 条")
    print(f"手动保留: {skipped_count} 条")

    if updated_count > 0 or conflict_resolved_count > 0:
        print(f"正在写入 {dev_file} ...")
        with open(dev_file, 'w', encoding='utf-8') as f:
            json.dump(dev_data, f, ensure_ascii=False, indent=2)
        print(f"{Colors.OKGREEN}写入成功！{Colors.ENDC}")
    else:
        print("没有变更需要写入。")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n操作已取消。")
    except Exception as e:
        print(f"\n发生错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        input("\n按回车键退出...")