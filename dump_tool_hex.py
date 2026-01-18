import struct
import json
import codecs

INPUT_BIN = "message_jp.bin"
OUTPUT_JSON = "dump_result_hex.json"

def read_info(blob, offset):
    if offset >= len(blob): return "<Err>", b''
    end = blob.find(b'\x00', offset)
    if end == -1: raw = blob[offset:]
    else: raw = blob[offset:end]

    try: text = raw.decode('shift-jis')
    except: text = "<DECODE_ERR>"
    return text, raw.hex()

def main():
    try:
        with open(INPUT_BIN, "rb") as f: data = f.read()
    except:
        print("缺少 message_jp.bin")
        return

    count = struct.unpack('<I', data[4:8])[0]
    results = []

    for i in range(count):
        curr = 12 + (i * 48)
        ints = struct.unpack('<12I', data[curr : curr+48])

        f_str, _ = read_info(data, ints[8])
        l_str, _ = read_info(data, ints[9])
        t_str, t_hex = read_info(data, ints[10])

        results.append({
            "id": i,
            "file": f_str,
            "label": l_str,
            "text": t_str,
            "hex": t_hex
        })

    with codecs.open(OUTPUT_JSON, 'w', 'utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("完成。请查看 json 中的 hex 字段。")

if __name__ == "__main__":
    main()