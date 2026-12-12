# SDGs 7.b.1 再生能源（人均瓦特）管理系統

本專案使用您提供的真實統計資料（10 國容量與人口資料、發電結構資料、台灣發電裝置容量年資料），提供：
- 國家全選、單選、複選與年份篩選
- 再生能源分項對比（風力、水力、太陽光電、生質能、地熱、廢棄物／其他，不合併）
- 非再生能源（化石燃料＋核能）發電量與佔比顯示
- 獨立單國詳細頁（`/country/<iso3>`），含發電結構圓餅圖、再生能源容量分項與單國 Excel 匯出
- 支援上傳真實 Excel/CSV 進行即時整合與匯出多工作表 `.xlsx`

## 上傳 GitHub 與部署 Render
1. 將 `sdg7b1_render_app/` 內所有檔案解壓並推送至 GitHub Repository。
2. 於 Render 建立 **Web Service**，連結該 Repository。
3. Render 會自動讀取 `render.yaml`（或使用 Build Command: `pip install -r requirements.txt`，Start Command: `gunicorn app:app`）。
