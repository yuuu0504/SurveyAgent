# Survey AI Agent

這是一個以 Python 開發的問卷 AI Agent，會透過多輪對話引導使用者填寫問卷，並在收集完整後將結果寫入 Google Sheets。

## 專案特色

- 支援多輪對話式問卷收集
- 使用 Pydantic 做資料驗證
- 自動將結果寫入 Google Sheets
- Google Sheet 首次建立時會自動補上標頭
- 支援 CLI 中斷與重新開始

## 安裝

1. 建立虛擬環境
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. 安裝依賴
   ```bash
   pip install -r requirements.txt
   ```
3. 複製環境變數範本並填入實際值
   ```bash
   copy .env.example .env
   ```
4. 準備 Google Service Account 憑證 JSON，並在 .env 中設定 GOOGLE_APPLICATION_CREDENTIALS。

## 執行

```bash
python main.py
```

## 無法讀取

- credentials.json中client_email手動加入到google sheets共用編輯

## 網域測試

1. 測試
   http://127.0.0.1:8000

2. 取得IPv4(區網實體 IP)
   ```bash
   ipconfig
   ```
   http://xxx.xxx.xx.xxx:8000

## 注意事項

- 需要提供有效的 OpenAI API Key，或使用 OpenAI 相容的 API 端點。
- Google Sheets 需要配置服務帳戶，並授予「編輯」權限。
- 問卷欄位會依序詢問，並在所有欄位收齊後自動寫入 Sheets。
