"""Import general-food XLSX records into the SQLite food repository."""

import math
import re
import zipfile
from xml.etree import ElementTree

try:
    from openpyxl import load_workbook
except ImportError:  # Keep the test fixture usable before requirements are installed.
    load_workbook = None


COLUMNS = {
    "food_id": "식품코드",
    "name": "식품명",
    "data_type": "데이터구분명",
    "category": "식품대분류명",
    "representative_name": "대표식품명",
    "subcategory": "식품중분류명",
    "basis": "영양성분함량기준량",
    "calories_per_100g": "에너지(kcal)",
    "carbohydrates_per_100g": "탄수화물(g)",
    "protein_per_100g": "단백질(g)",
    "fat_per_100g": "지방(g)",
    "source": "출처명",
    "serving": "1인(회)분량 참고량",
}


def _number(value):
    if value is None or not str(value).strip():
        raise ValueError("missing nutrition")
    result = float(str(value).strip())
    if not math.isfinite(result) or result < 0:
        raise ValueError("invalid nutrition")
    return result


def _serving_grams(value):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*g\s*", str(value or ""), re.I)
    if not match:
        return None
    result = float(match.group(1))
    return result if math.isfinite(result) and result > 0 else None


def _rows_with_openpyxl(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        values = sheet.iter_rows(values_only=True)
        headers = list(next(values))
        for row in values:
            yield dict(zip(headers, row))
    finally:
        workbook.close()


def _rows_from_minimal_xlsx(path):
    namespace = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    rows = root.findall(".//x:row", namespace)
    values = []
    for row in rows:
        current = []
        for cell in row.findall("x:c", namespace):
            text = cell.find("x:is/x:t", namespace)
            current.append(text.text if text is not None else "")
        values.append(current)
    headers = values[0]
    return (dict(zip(headers, row)) for row in values[1:])


def import_food_xlsx(xlsx_path, repository):
    """Import valid 100g XLSX food records into a FoodRepository."""
    repository.migrate_metadata()
    rows = _rows_with_openpyxl(xlsx_path) if load_workbook else _rows_from_minimal_xlsx(xlsx_path)
    stats = {"total_rows": 0, "inserted_rows": 0, "excluded_rows": 0, "duplicate_rows": 0}
    required = (
        COLUMNS["food_id"], COLUMNS["name"], COLUMNS["basis"],
        COLUMNS["calories_per_100g"], COLUMNS["carbohydrates_per_100g"],
        COLUMNS["protein_per_100g"], COLUMNS["fat_per_100g"], COLUMNS["source"],
    )
    first = True
    for row in rows:
        if first:
            missing = [name for name in required if name not in row]
            if missing:
                raise ValueError(f"missing XLSX header: {missing}")
            first = False
        stats["total_rows"] += 1
        basis = str(row.get(COLUMNS["basis"]) or "").strip().lower().replace(" ", "")
        if basis != "100g":
            stats["excluded_rows"] += 1
            continue
        food_id = str(row.get(COLUMNS["food_id"]) or "").strip()
        name = str(row.get(COLUMNS["name"]) or "").strip()
        source = str(row.get(COLUMNS["source"]) or "").strip()
        if not food_id or not name or not source:
            stats["excluded_rows"] += 1
            continue
        try:
            food = {
                "food_id": food_id, "name": name, "source": source,
                "calories_per_100g": _number(row.get(COLUMNS["calories_per_100g"])),
                "carbohydrates_per_100g": _number(row.get(COLUMNS["carbohydrates_per_100g"])),
                "protein_per_100g": _number(row.get(COLUMNS["protein_per_100g"])),
                "fat_per_100g": _number(row.get(COLUMNS["fat_per_100g"])),
                "data_type": row.get(COLUMNS["data_type"]),
                "category": row.get(COLUMNS["category"]),
                "representative_name": row.get(COLUMNS["representative_name"]),
                "subcategory": row.get(COLUMNS["subcategory"]),
                "serving_size_g": _serving_grams(row.get(COLUMNS["serving"])),
            }
        except (TypeError, ValueError):
            stats["excluded_rows"] += 1
            continue
        if repository.get_by_id(food_id) is not None:
            stats["duplicate_rows"] += 1
            continue
        repository.add_food(food)
        stats["inserted_rows"] += 1
    return stats
