import struct
import os
import glob

# 現在のフォルダ（およびサブフォルダ）から .pmx ファイルを自動検索
pmx_files = glob.glob("**/*.pmx", recursive=True)
# すでに変換済みの _mixamo.pmx は除外
pmx_files = [f for f in pmx_files if not f.endswith("_mixamo.pmx")]

BONE_MAP = {
    "センター": "mixamorig:Hips",
    "下半身": "mixamorig:Pelvis",
    "上半身": "mixamorig:Spine",
    "上半身2": "mixamorig:Spine2",
    "首": "mixamorig:Neck",
    "頭": "mixamorig:Head",
    "左肩": "mixamorig:LeftShoulder",
    "左腕": "mixamorig:LeftArm",
    "左ひじ": "mixamorig:LeftForeArm",
    "左手首": "mixamorig:LeftHand",
    "左親指０": "mixamorig:LeftHandThumb1",
    "左親指１": "mixamorig:LeftHandThumb2",
    "左親指２": "mixamorig:LeftHandThumb3",
    "左人指１": "mixamorig:LeftHandIndex1",
    "左人指２": "mixamorig:LeftHandIndex2",
    "左人指３": "mixamorig:LeftHandIndex3",
    "左中指１": "mixamorig:LeftHandMiddle1",
    "左中指２": "mixamorig:LeftHandMiddle2",
    "左中指３": "mixamorig:LeftHandMiddle3",
    "左薬指１": "mixamorig:LeftHandRing1",
    "左薬指２": "mixamorig:LeftHandRing2",
    "左薬指３": "mixamorig:LeftHandRing3",
    "左小指１": "mixamorig:LeftHandPinky1",
    "左小指２": "mixamorig:LeftHandPinky2",
    "左小指３": "mixamorig:LeftHandPinky3",
    "右肩": "mixamorig:RightShoulder",
    "右腕": "mixamorig:RightArm",
    "右ひじ": "mixamorig:RightForeArm",
    "右手首": "mixamorig:RightHand",
    "右親指０": "mixamorig:RightHandThumb1",
    "右親指１": "mixamorig:RightHandThumb2",
    "右親指２": "mixamorig:RightHandThumb3",
    "右人指１": "mixamorig:RightHandIndex1",
    "右人指２": "mixamorig:RightHandIndex2",
    "右人指３": "mixamorig:RightHandIndex3",
    "右中指１": "mixamorig:RightHandMiddle1",
    "右中指２": "mixamorig:RightHandMiddle2",
    "右中指３": "mixamorig:RightHandMiddle3",
    "右薬指１": "mixamorig:RightHandRing1",
    "右薬指２": "mixamorig:RightHandRing2",
    "右薬指３": "mixamorig:RightHandRing3",
    "右小指１": "mixamorig:RightHandPinky1",
    "右小指２": "mixamorig:RightHandPinky2",
    "右小指３": "mixamorig:RightHandPinky3",
    "左足": "mixamorig:LeftUpLeg",
    "左ひざ": "mixamorig:LeftLeg",
    "左足首": "mixamorig:LeftFoot",
    "左つま先": "mixamorig:LeftToeBase",
    "右足": "mixamorig:RightUpLeg",
    "右ひざ": "mixamorig:RightLeg",
    "右足首": "mixamorig:RightFoot",
    "右つま先": "mixamorig:RightToeBase",
}

def convert_pmx(input_path, output_path):
    with open(input_path, "rb") as f:
        data = f.read()

    pos = 0
    if data[pos:pos+4] != b"PMX ":
        raise ValueError("PMXファイルではありません")
    pos += 8

    globals_count = data[pos]
    pos += 1
    globals_data = data[pos:pos+globals_count]
    pos += globals_count

    enc_type = globals_data[0]
    encoding = "utf-16-le" if enc_type == 0 else "utf-8"
    additional_uv = globals_data[1]
    vertex_idx_size = globals_data[2]
    tex_idx_size = globals_data[3]
    mat_idx_size = globals_data[4]
    bone_idx_size = globals_data[5]

    def read_text():
        nonlocal pos
        length = struct.unpack("<i", data[pos:pos+4])[0]
        pos += 4
        text = data[pos:pos+length].decode(encoding, errors="replace")
        pos += length
        return text

    def pack_text(text):
        encoded = text.encode(encoding)
        return struct.pack("<i", len(encoded)) + encoded

    for _ in range(4):
        read_text()

    vertex_count = struct.unpack("<i", data[pos:pos+4])[0]
    pos += 4
    for _ in range(vertex_count):
        pos += 12 + 12 + 8 + (16 * additional_uv)
        weight_type = data[pos]
        pos += 1
        if weight_type == 0:
            pos += bone_idx_size
        elif weight_type == 1:
            pos += bone_idx_size * 2 + 4
        elif weight_type == 2:
            pos += bone_idx_size * 4 + 16
        elif weight_type == 3:
            pos += bone_idx_size * 2 + 4 + 36
        elif weight_type == 4:
            pos += bone_idx_size * 4 + 16
        pos += 4

    surface_count = struct.unpack("<i", data[pos:pos+4])[0]
    pos += 4 + surface_count * vertex_idx_size

    tex_count = struct.unpack("<i", data[pos:pos+4])[0]
    pos += 4
    for _ in range(tex_count):
        read_text()

    mat_count = struct.unpack("<i", data[pos:pos+4])[0]
    pos += 4
    for _ in range(mat_count):
        read_text()
        read_text()
        pos += 16 + 12 + 4 + 12 + 1 + 16 + 4
        pos += tex_idx_size + tex_idx_size + 1
        toon_flag = data[pos]
        pos += 1 + (1 if toon_flag == 1 else tex_idx_size)
        read_text()
        pos += 4

    bone_section_start = pos
    bone_count = struct.unpack("<i", data[pos:pos+4])[0]
    pos += 4

    out_bones = bytearray()
    out_bones += struct.pack("<i", bone_count)
    renamed_count = 0

    for _ in range(bone_count):
        name_jp = read_text()
        name_en = read_text()

        if name_jp in BONE_MAP:
            new_name = BONE_MAP[name_jp]
            name_jp = new_name
            name_en = new_name
            renamed_count += 1

        out_bones += pack_text(name_jp)
        out_bones += pack_text(name_en)

        b_start = pos
        pos += 12 + bone_idx_size + 4
        flag = struct.unpack("<H", data[pos:pos+2])[0]
        pos += 2

        if flag & 0x0001:
            pos += bone_idx_size
        else:
            pos += 12
        if (flag & 0x0100) or (flag & 0x0200):
            pos += bone_idx_size + 4
        if flag & 0x0400:
            pos += 12
        if flag & 0x0800:
            pos += 24
        if flag & 0x2000:
            pos += 4
        if flag & 0x0020:
            pos += bone_idx_size + 8
            ik_link_count = struct.unpack("<i", data[pos:pos+4])[0]
            pos += 4
            for _ in range(ik_link_count):
                pos += bone_idx_size
                angle_limit = data[pos]
                pos += 1 + (24 if angle_limit == 1 else 0)

        out_bones += data[b_start:pos]

    new_data = data[:bone_section_start] + bytes(out_bones) + data[pos:]
    with open(output_path, "wb") as f:
        f.write(new_data)

    print(f"完了！ '{input_path}' から {renamed_count} 個のボーンを変換し、'{output_path}' に保存しました。")

if __name__ == "__main__":
    if not pmx_files:
        print("エラー: このフォルダ（およびサブフォルダ）内に .pmx ファイルが1つも見つかりません。")
    else:
        for f in pmx_files:
            base, ext = os.path.splitext(f)
            out_f = f"{base}_mixamo{ext}"
            convert_pmx(f, out_f)