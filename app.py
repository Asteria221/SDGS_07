import io
import json
import os
from functools import lru_cache
from flask import Flask, jsonify, render_template, request, send_file
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "data", "dataset.json")

COUNTRY_META = {
    "NOR": ("挪威", "Norway"),
    "DEU": ("德國", "Germany"),
    "AUS": ("澳洲", "Australia"),
    "USA": ("美國", "United States"),
    "CHN": ("中國", "China"),
    "JPN": ("日本", "Japan"),
    "BRA": ("巴西", "Brazil"),
    "GBR": ("英國", "United Kingdom"),
    "TWN": ("台灣", "Taiwan"),
    "KOR": ("韓國", "South Korea"),
}


@lru_cache(maxsize=1)
def load_dataset():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def filter_records(years=None, countries=None):
    data = load_dataset()
    recs = data["records"]
    if years:
        year_set = {int(y) for y in years}
        recs = [r for r in recs if r["year"] in year_set]
    if countries:
        c_set = {c.upper() for c in countries}
        recs = [r for r in recs if r["iso3"] in c_set]
    return recs


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/healthz")
def healthz():
    return "ok", 200
    
@app.route("/country/<iso3>")
def country_detail(iso3):
    code = iso3.upper()
    if code not in COUNTRY_META:
        return "找不到該國家代碼", 404
    zh, en = COUNTRY_META[code]
    return render_template("country.html", iso3=code, country_zh=zh, country_en=en)


@app.route("/api/data")
def api_data():
    data = load_dataset()
    years_param = request.args.get("years", "")
    countries_param = request.args.get("countries", "")
    years = [y.strip() for y in years_param.split(",") if y.strip()] if years_param else None
    countries = [c.strip() for c in countries_param.split(",") if c.strip()] if countries_param else None
    recs = filter_records(years=years, countries=countries)
    return jsonify({
        "records": recs,
        "tw_official_capacity": data["tw_official_capacity"],
        "countries": [{"iso3": k, "zh": v[0], "en": v[1]} for k, v in COUNTRY_META.items()],
    })


@app.route("/api/export/excel")
def api_export_excel():
    years_param = request.args.get("years", "")
    countries_param = request.args.get("countries", "")
    scope = request.args.get("scope", "filtered")
    years = [y.strip() for y in years_param.split(",") if y.strip()] if years_param else None
    countries = [c.strip() for c in countries_param.split(",") if c.strip()] if countries_param else None
    recs = filter_records(years=years, countries=countries)

    wb = Workbook()
    ws = wb.active
    ws.title = "SDGs_7b1_明細"

    headers = [
        "國家", "ISO3", "年份", "人口", "再生能源人均瓦特(W/人)",
        "風力容量(MW)", "水力容量(MW)", "太陽光電容量(MW)", "生質能容量(MW)",
        "地熱容量(MW)", "廢棄物容量(MW)", "其他再生容量(MW)", "再生能源總容量(MW)",
        "再生能源發電(TWh)", "化石燃料發電(TWh)", "核能發電(TWh)",
        "非再生能源合計(TWh)", "總發電量(TWh)", "再生能源佔比(%)", "非再生能源佔比(%)",
        "容量資料來源", "人口資料來源"
    ]
    header_fill = PatternFill("solid", fgColor="8B5E3C")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in recs:
        ws.append([
            r["country_zh"], r["iso3"], r["year"], r["population"], r["sdg_7b1_w_pc"],
            r["cap_wind_mw"], r["cap_hydro_mw"], r["cap_solar_mw"], r["cap_bio_mw"],
            r["cap_geo_mw"], r["cap_waste_mw"], r["cap_other_mw"], r["cap_re_total_mw"],
            r["gen_re_total_twh"], r["gen_fossil_twh"], r["gen_nuclear_twh"],
            r["gen_non_re_twh"], r["gen_total_twh"], r["re_gen_share_pct"], r["non_re_gen_share_pct"],
            r["capacity_source"], r["population_source"]
        ])

    ws.freeze_panes = "A2"
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 42)

    if any(r["iso3"] == "TWN" for r in recs):
        ws_tw = wb.create_sheet("台灣官方裝置容量")
        tw_data = load_dataset()["tw_official_capacity"]
        tw_headers = [
            "年份", "單位", "全國總裝置容量", "抽蓄水力", "火力合計", "燃煤", "燃油", "燃氣",
            "核能", "再生能源合計", "慣常水力", "地熱", "太陽光電", "風力", "生質能", "廢棄物"
        ]
        ws_tw.append(tw_headers)
        for col_idx in range(1, len(tw_headers) + 1):
            c = ws_tw.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
        for row in tw_data:
            ws_tw.append([
                row["year"], row["unit"], row["total_mw"], row["pumped_hydro_mw"],
                row["fossil_mw"], row["coal_mw"], row["oil_mw"], row["gas_mw"],
                row["nuclear_mw"], row["re_total_mw"], row["hydro_mw"], row["geo_mw"],
                row["solar_mw"], row["wind_mw"], row["bio_mw"], row["waste_mw"]
            ])
        ws_tw.freeze_panes = "A2"

    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    filename = f"SDG_7b1_{scope}_{countries_param or 'ALL'}.xlsx".replace(",", "_")
    return send_file(
        bio,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/api/import/excel", methods=["POST"])
def api_import_excel():
    if "file" not in request.files:
        return jsonify({"error": "未收到檔案"}), 400
    f = request.files["file"]
    ext = os.path.splitext(f.filename or "")[1].lower()
    try:
        if ext == ".csv":
            df = pd.read_csv(f)
        else:
            df = pd.read_excel(f)
        return jsonify({
            "filename": f.filename,
            "rows": int(len(df)),
            "columns": [str(c) for c in df.columns],
            "preview": df.head(20).fillna("").to_dict(orient="records"),
        })
    except Exception as exc:
        return jsonify({"error": f"解析失敗：{exc}"}), 400


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
