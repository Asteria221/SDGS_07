# SDGs 7.b.1 再生能源（人均瓦特）管理系統

## 專案結構（請將本資料夾「裡面的內容」推到 GitHub 根目錄）
```
app.py
requirements.txt
render.yaml
templates/index.html
templates/country.html
data/dataset.json
```

## 部署到 Render
1. 將上述檔案推送到 GitHub Repository 根目錄（app.py 必須在根目錄）。
2. Render → New → Web Service（或 Blueprint），連結該 Repository。
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `gunicorn app:app`
