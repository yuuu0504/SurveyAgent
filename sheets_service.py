import os
from datetime import datetime
from typing import Any, Dict

import gspread
from dotenv import load_dotenv

load_dotenv()


def _get_service_account_client() -> gspread.Client:
    """建立 Google Sheets 客戶端。"""
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if not credentials_path:
        raise RuntimeError("GOOGLE_APPLICATION_CREDENTIALS 未設定。請在 .env 中提供憑證檔案路徑。")

    if not os.path.exists(credentials_path):
        raise FileNotFoundError(f"找不到 Google 憑證檔案: {credentials_path}")

    return gspread.service_account(filename=credentials_path)


def submit_to_google_sheet(data: Dict[str, Any]) -> Dict[str, Any]:
    """將問卷資料寫入 Google Sheet，並附上時間戳記。"""
    sheet_name = os.getenv("GOOGLE_SHEET_NAME", "survey_results").strip()
    if not sheet_name:
        raise ValueError("GOOGLE_SHEET_NAME 未設定。")

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row_data = {"timestamp": timestamp, **data}
    headers = ["timestamp", "name", "frequency", "satisfaction", "feedback"]
    values = [row_data.get(header, "") for header in headers]

    try:
        client = _get_service_account_client()
        spreadsheet = client.open(sheet_name)
    except gspread.exceptions.SpreadsheetNotFound:
        spreadsheet = client.create(sheet_name)
    except Exception as exc:
        raise RuntimeError(f"連線 Google Sheets 失敗: {exc}") from exc

    worksheet = spreadsheet.sheet1
    existing_values = worksheet.get_all_values()
    if not existing_values or existing_values[0] != headers:
        worksheet.insert_row(headers, 1)

    worksheet.append_row(values)

    return {
        "status": "success",
        "sheet_name": sheet_name,
        "timestamp": timestamp,
    }
