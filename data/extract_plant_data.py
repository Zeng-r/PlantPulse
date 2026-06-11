"""
从中国植物物种名录(2025版) MDB 提取数据，导出为 JSON 查找表
用途：学名→中文名 本地查表，零成本
"""

import pyodbc
import json
import os
from collections import defaultdict

MDB_PATH = os.path.join(os.path.dirname(__file__), "sp2000-2025_植物完整版V1.01.mdb")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "plant_db")

def extract():
    conn_str = r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=" + MDB_PATH
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # ==================== 1. 提取 scientific_names ====================
    print("[1/4] 提取 scientific_names ...")
    cursor.execute(
        "SELECT s.name_code, s.canonical_name, s.genus, s.genus_c, "
        "s.species, s.species_c, s.Family, s.Phylum, s.[Class], "
        "s.is_accepted_name, s.sp2000_status_id "
        "FROM scientific_names s"
    )
    cols = [d[0] for d in cursor.description]

    # 按学名和中文名建立索引
    by_canonical = {}   # canonical_name (lower) -> plant info
    by_species_c = {}   # species_c (中文种名) -> plant info
    by_genus_c = defaultdict(list)  # genus_c (中文属名) -> [plant info]

    count = 0
    for row in cursor.fetchall():
        d = dict(zip(cols, row))
        # 只保留接受名 (is_accepted_name=1) 和有效状态 (sp2000_status_id=1)
        if d.get("is_accepted_name") != 1:
            continue
        if d.get("sp2000_status_id") not in (1,):  # 1=accepted
            continue

        canonical = (d.get("canonical_name") or "").strip()
        species_c = (d.get("species_c") or "").strip()
        genus_c = (d.get("genus_c") or "").strip()
        family = (d.get("Family") or "").strip()

        if not canonical:
            continue

        info = {
            "nameCode": d.get("name_code", ""),
            "canonicalName": canonical,
            "genus": (d.get("genus") or "").strip(),
            "genusC": genus_c,
            "species": (d.get("species") or "").strip(),
            "speciesC": species_c,
            "family": family,
            "phylum": (d.get("Phylum") or "").strip(),
            "class_": (d.get("Class") or "").strip(),
        }

        # 按学名索引（去重，保留第一条）
        key = canonical.lower()
        if key not in by_canonical:
            by_canonical[key] = info

        # 按中文种名索引
        if species_c and species_c not in by_species_c:
            by_species_c[species_c] = info

        # 按中文属名索引
        if genus_c:
            by_genus_c[genus_c].append(info)

        count += 1

    print(f"  提取了 {count} 条接受名")
    print(f"  by_canonical: {len(by_canonical)} 条")
    print(f"  by_species_c: {len(by_species_c)} 条")

    # ==================== 2. 提取 common_names ====================
    print("[2/4] 提取 common_names ...")
    cursor.execute(
        "SELECT c.name_code, c.common_name, c.language, c.country "
        "FROM common_names c "
        "WHERE c.language = 'Chinese'"
    )
    cols_c = [d[0] for d in cursor.description]

    # name_code -> [common_names]
    common_by_code = defaultdict(list)
    # common_name -> name_code (反向索引)
    by_common_name = {}

    for row in cursor.fetchall():
        d = dict(zip(cols_c, row))
        name_code = d.get("name_code", "")
        common = (d.get("common_name") or "").strip()
        if not common or not name_code:
            continue
        common_by_code[name_code].append(common)
        if common not in by_common_name:
            by_common_name[common] = name_code

    print(f"  中文俗名: {len(by_common_name)} 条")

    # ==================== 3. 提取 distribution ====================
    print("[3/4] 提取 distribution ...")
    cursor.execute("SELECT name_code, distribution_c FROM distribution")
    dist_by_code = {}
    for row in cursor.fetchall():
        code = row.name_code
        dist = (row.distribution_c or "").strip()
        if code and dist:
            dist_by_code[code] = dist

    print(f"  分布信息: {len(dist_by_code)} 条")

    # ==================== 4. 组装并导出 JSON ====================
    print("[4/4] 组装并导出 JSON ...")

    # 4a. 主查找表：canonical_name (lower) -> 完整信息
    lookup_table = {}
    for key, info in by_canonical.items():
        name_code = info["nameCode"]
        entry = {
            "canonicalName": info["canonicalName"],
            "genus": info["genus"],
            "genusC": info["genusC"],
            "speciesC": info["speciesC"],
            "family": info["family"],
            "phylum": info["phylum"],
            "class": info["class_"],
            "commonNames": common_by_code.get(name_code, []),
            "distribution": dist_by_code.get(name_code, ""),
        }
        # 如果 speciesC 为空但有俗名，取第一个俗名作为中文名
        if not entry["speciesC"] and entry["commonNames"]:
            entry["speciesC"] = entry["commonNames"][0]
        lookup_table[key] = entry

    # 4b. 中文种名索引：speciesC -> canonicalName (lower)
    chinese_index = {}
    for name, info in by_species_c.items():
        chinese_index[name] = info["canonicalName"].lower()

    # 4c. 中文俗名索引：commonName -> canonicalName (lower)
    common_index = {}
    for common_name, name_code in by_common_name.items():
        # 找到对应的 canonical_name
        if name_code in {info["nameCode"] for info in by_canonical.values()}:
            for key, info in by_canonical.items():
                if info["nameCode"] == name_code:
                    common_index[common_name] = key
                    break

    # 导出
    output_files = {
        "plant_lookup.json": lookup_table,
        "chinese_name_index.json": chinese_index,
        "common_name_index.json": common_index,
    }

    for filename, data in output_files.items():
        filepath = os.path.join(OUTPUT_DIR, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=None, separators=(",", ":"))
        size_mb = os.path.getsize(filepath) / 1024 / 1024
        print(f"  {filename}: {len(data)} 条, {size_mb:.1f} MB")

    # 验证：搜索几个常见植物
    print("\n--- 验证 ---")
    test_searches = ["Epipremnum aureum", "Monstera deliciosa", "Rosa chinensis", "Chlorophytum comosum"]
    for q in test_searches:
        result = lookup_table.get(q.lower())
        if result:
            print(f"  {q} -> {result['speciesC']} ({result['genusC']}, {result['family']})")
        else:
            print(f"  {q} -> 未找到")

    conn.close()
    print("\n提取完成!")

if __name__ == "__main__":
    extract()
