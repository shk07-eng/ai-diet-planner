import zipfile
from xml.sax.saxutils import escape

import pytest

from app.food_repository import FoodRepository
from app.food_xlsx_importer import import_food_xlsx


HEADERS = [
    "식품코드", "식품명", "데이터구분명", "식품기원명", "식품대분류명",
    "대표식품명", "식품중분류명", "영양성분함량기준량", "에너지(kcal)",
    "탄수화물(g)", "단백질(g)", "지방(g)", "출처명", "1인(회)분량 참고량", "식품중량",
]

REQUIRED_HEADERS = [
    HEADERS[index] for index in (0, 1, 7, 8, 9, 10, 11, 12)
]


def make_row(food_id="G001", name="고구마", basis="100g", serving="150g", **overrides):
    row = dict(zip(HEADERS, [
        food_id, name, "일반식품", "식물성", "곡류 및 서류", name,
        "서류", basis, "128", "30", "1.4", "0.2", "test-source", serving, "150g",
    ]))
    row.update(overrides)
    return row


def write_xlsx(tmp_path, rows, headers=HEADERS):
    path = tmp_path / "foods.xlsx"
    cells = []
    for row_index, row in enumerate([dict(zip(headers, headers)), *rows], 1):
        values = []
        for col_index, header in enumerate(headers, 1):
            value = row.get(header, "")
            column = chr(64 + col_index)
            values.append(f'<c r="{column}{row_index}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>')
        cells.append(f'<row r="{row_index}">' + "".join(values) + "</row>")
    sheet = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + "".join(cells) + "</sheetData></worksheet>"
    content_types = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
    workbook = '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    rels = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    return path


def repo(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()
    return repository


def test_existing_food_survives_metadata_schema_migration(tmp_path):
    repository = repo(tmp_path)
    repository.add_food({"food_id": "OLD", "name": "기존 음식", "calories_per_100g": 100, "carbohydrates_per_100g": 10, "protein_per_100g": 5, "fat_per_100g": 2, "source": "old"})

    repository.migrate_metadata()

    assert repository.get_by_id("OLD")["name"] == "기존 음식"
    repository.close()


def test_metadata_migration_is_safe_to_repeat(tmp_path):
    repository = repo(tmp_path)
    repository.migrate_metadata()
    repository.migrate_metadata()
    repository.close()


def test_xlsx_general_food_is_imported_with_metadata(tmp_path):
    path = write_xlsx(tmp_path, [make_row()])
    repository = repo(tmp_path)

    stats = import_food_xlsx(path, repository)

    assert stats["inserted_rows"] == 1
    assert repository.get_by_id("G001")["category"] == "곡류 및 서류"
    repository.close()


def test_xlsx_columns_map_to_food_and_metadata_fields(tmp_path):
    path = write_xlsx(tmp_path, [make_row()])
    repository = repo(tmp_path)

    import_food_xlsx(path, repository)

    food = repository.get_by_id("G001")
    assert food["name"] == "고구마"
    assert food["data_type"] == "일반식품"
    assert food["representative_name"] == "고구마"
    assert food["subcategory"] == "서류"
    repository.close()


def test_xlsx_100ml_rows_are_excluded(tmp_path):
    path = write_xlsx(tmp_path, [make_row("G002", "음료", basis="100ml")])
    repository = repo(tmp_path)

    stats = import_food_xlsx(path, repository)

    assert stats["excluded_rows"] == 1
    assert repository.get_by_id("G002") is None
    repository.close()


@pytest.mark.parametrize("value", ["", "NaN", "Infinity", "-1"])
def test_xlsx_missing_or_invalid_nutrition_is_excluded(tmp_path, value):
    path = write_xlsx(tmp_path, [make_row(**{"에너지(kcal)": value})])
    repository = repo(tmp_path)

    assert import_food_xlsx(path, repository)["excluded_rows"] == 1
    repository.close()


def test_existing_food_code_is_not_overwritten(tmp_path):
    path = write_xlsx(tmp_path, [make_row("OLD")])
    repository = repo(tmp_path)
    repository.add_food({"food_id": "OLD", "name": "기존", "calories_per_100g": 100, "carbohydrates_per_100g": 1, "protein_per_100g": 1, "fat_per_100g": 1, "source": "old"})

    stats = import_food_xlsx(path, repository)

    assert stats["duplicate_rows"] == 1
    assert repository.get_by_id("OLD")["name"] == "기존"
    repository.close()


def test_csv_importer_interface_remains_available():
    from app.food_importer import import_food_csv

    assert callable(import_food_csv)


def test_general_and_processed_foods_can_be_searched_together(tmp_path):
    repository = repo(tmp_path)
    repository.add_food({"food_id": "P001", "name": "가공식품", "calories_per_100g": 100, "carbohydrates_per_100g": 1, "protein_per_100g": 1, "fat_per_100g": 1, "source": "processed"})
    path = write_xlsx(tmp_path, [make_row()])
    import_food_xlsx(path, repository)

    assert len(repository.search_by_name("식품")) >= 1
    repository.close()


@pytest.mark.parametrize("serving", ["한 개", "150ml", "", "약 150g"])
def test_invalid_serving_quantity_is_kept_as_null_metadata(tmp_path, serving):
    path = write_xlsx(tmp_path, [make_row(serving=serving)])
    repository = repo(tmp_path)

    stats = import_food_xlsx(path, repository)

    assert stats["inserted_rows"] == 1
    assert repository.get_by_id("G001")["serving_size_g"] is None
    repository.close()


def test_missing_serving_value_is_kept_with_null_metadata(tmp_path):
    path = write_xlsx(tmp_path, [make_row(serving="")])
    repository = repo(tmp_path)

    stats = import_food_xlsx(path, repository)

    assert stats["inserted_rows"] == 1
    assert repository.get_by_id("G001")["serving_size_g"] is None
    repository.close()


def test_optional_metadata_headers_may_be_missing(tmp_path):
    path = write_xlsx(tmp_path, [make_row()], headers=REQUIRED_HEADERS)
    repository = repo(tmp_path)

    stats = import_food_xlsx(path, repository)

    assert stats["inserted_rows"] == 1
    food = repository.get_by_id("G001")
    assert food["serving_size_g"] is None
    assert food["data_type"] is None
    repository.close()


def test_missing_required_nutrition_is_still_excluded(tmp_path):
    path = write_xlsx(
        tmp_path,
        [make_row(**{"에너지(kcal)": ""})],
    )
    repository = repo(tmp_path)

    assert import_food_xlsx(path, repository)["excluded_rows"] == 1
    assert repository.get_by_id("G001") is None
    repository.close()
