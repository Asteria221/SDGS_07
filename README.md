# SDG 7.b.1 再生能源（人均瓦特）管理系統

比較 10 國（挪威、德國、澳洲、美國、中國、日本、巴西、英國、台灣、韓國）的再生能源裝置容量 W/人。
再生能源分技術呈現（風力／水力／太陽光電／生質能／地熱／廢棄物／其他），並列出非再生能源與占比；單一國家有獨立頁面（圓餅圖）；支援 Excel 匯出與匯入整合。

## 資料（全部來自提供的原始檔，執行時不連外網、不估算）
| 項目 | 來源檔 (`data/raw/`) |
|---|---|
| 台灣以外 9 國 裝置容量、全部 10 國 發電量 | `ember_yearly_global.csv`（Ember） |
| 台灣 裝置容量 | `taiwan_capacity_moea.csv`（經濟部能源署，千瓩＝MW） |
| 台灣以外 9 國 人口 | `worldbank_sp_pop_totl.zip`（SP.POP.TOTL） |
| 台灣 人口 | `taiwan_population_moi.ods`（內政部戶政司） |
| 再生占比對照 | `irena_reshare.xlsx`（IRENA RESHARE，檔內無美／英／台） |

`W/人 = 再生能源裝置容量(MW) × 1,000,000 ÷ 人口`。來源檔沒有的項目顯示「—」。

## 本機執行
```bash
pip install -r requirements.txt
python app.py        # http://127.0.0.1:5000
```
更新原始檔後重建資料：`pip install -r requirements-build.txt && python build_data.py`，再提交 `data/processed/dataset.json`。

## 部署到 Render
1. 推上 GitHub。
2. Render → New → Blueprint（讀取 `render.yaml`）或 New Web Service：Build `pip install -r requirements.txt`，Start `gunicorn app:app --bind 0.0.0.0:$PORT`。
3. 匯入的 Excel 資料存在伺服器檔案（`data/user_import.json`），免費方案重啟後會還原；長期資料請改 `data/raw` 重建。
