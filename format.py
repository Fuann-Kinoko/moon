import json
import os
from collections import defaultdict

def main():
    input_file = "DEV_translation.json"
    output_dir = "paratranz"

    if not os.path.exists(input_file):
        print(f"错误: 找不到文件 {input_file}")
        return

    os.makedirs(output_dir, exist_ok=True)

    print(f"正在读取 {input_file}...")
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"错误: JSON文件格式不正确: {e}")
        return

    file_groups = defaultdict(list)

    stats = {'total': 0, 'translated': 0}

    print("正在处理数据并生成格式...")

    for item in data:
        filename = item.get('file', 'unknown.c')
        label = item.get('label', '')
        uid = item.get('id', '')
        text = item.get('text', '')
        translation = item.get('translation', '')
        # 构建 unique key：文件名(去后缀)__标签__ID
        file_key = os.path.splitext(filename)[0] # fcat_str.c -> fcat_str
        unique_key = f"{file_key}__{label}__{uid}"

        new_item = {
            "key": unique_key,
            "original": text,
            "translation": translation,
        }

        file_groups[filename].append(new_item)

        stats['total'] += 1
        if translation:
            stats['translated'] += 1

    print("-" * 40)
    for filename, items in file_groups.items():
        json_name = os.path.splitext(filename)[0] + ".json"
        output_path = os.path.join(output_dir, json_name)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=2)

        file_trans_count = sum(1 for i in items if i['translation'])
        file_percent = (file_trans_count / len(items)) * 100
        print(f"✓ 生成: {json_name:<20} (条目: {len(items):<4} 进度: {file_percent:>5.1f}%)")

    print("-" * 40)
    total_percent = (stats['translated'] / stats['total'] * 100) if stats['total'] > 0 else 0
    print(f"处理完成！")
    print(f"总文件数: {len(file_groups)}")
    print(f"总条目数: {stats['total']}")
    print(f"总体进度: {stats['translated']}/{stats['total']} ({total_percent:.1f}%)")
    print(f"输出目录: ./{output_dir}/")

if __name__ == "__main__":
    main()