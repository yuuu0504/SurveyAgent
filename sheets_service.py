import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import gspread
from dotenv import load_dotenv

load_dotenv()

HEADERS = [
    "timestamp",
    "name",
    "coffee_frequency",
    "brand_importance",
    "caffeine_label_importance",
    "suggestions",
]
PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_credentials_path() -> str:
    """解析 Google 憑證檔案路徑，支援相對路徑與專案根目錄。"""
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if not credentials_path:
        fallback = PROJECT_ROOT / "credentials.json"
        if fallback.exists():
            return str(fallback)
        raise RuntimeError(
            "GOOGLE_APPLICATION_CREDENTIALS 未設定。請在 .env 中提供憑證檔案路徑，或將 credentials.json 放在專案根目錄。"
        )

    path = Path(credentials_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path

    if not path.exists():
        raise FileNotFoundError(f"找不到 Google 憑證檔案: {path}")

    return str(path)


def _get_service_account_client() -> gspread.Client:
    """建立 Google Sheets 客戶端。"""
    credentials_path = _resolve_credentials_path()
    return gspread.service_account(filename=credentials_path)


def _ensure_sheet_headers(worksheet: Any) -> None:
    """確保 Google Sheet 的第一列為標頭。"""
    existing_values = worksheet.get_all_values()
    if not existing_values or existing_values[0] != HEADERS:
        worksheet.insert_row(HEADERS, 1)


def submit_to_google_sheet(data: Dict[str, Any]) -> Dict[str, Any]:
    """將問卷資料寫入 Google Sheet，並附上時間戳記。"""
    sheet_name = os.getenv("GOOGLE_SHEET_NAME", "survey_results").strip()
    if not sheet_name:
        raise ValueError("GOOGLE_SHEET_NAME 未設定。")

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row_data = {"timestamp": timestamp, **data}
    values = [row_data.get(header, "") for header in HEADERS]

    try:
        client = _get_service_account_client()
        spreadsheet = client.open(sheet_name)
    except gspread.exceptions.SpreadsheetNotFound:
        spreadsheet = client.create(sheet_name)
    except Exception as exc:
        raise RuntimeError(f"連線 Google Sheets 失敗: {exc}") from exc

    worksheet = spreadsheet.sheet1
    _ensure_sheet_headers(worksheet)
    worksheet.append_row(values)

    return {
        "status": "success",
        "sheet_name": sheet_name,
        "timestamp": timestamp,
    }
