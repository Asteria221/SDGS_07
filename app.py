"""SDG 7.b.1 再生能源（人均瓦特）管理系統 — Flask 後端。
資料全部來自 data/processed/dataset.json（由使用者提供的原始檔建置），執行期不連外網。"""
import gzip, hashlib, io, json, os, threading
from pathlib import Path
from flask import (Flask, Response, abort, flash, redirect, render_template, request,
                   send_file, url_for)
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from calc import TECH, derive, tech_meta

ROOT = Path(__file__).parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
BASE_FILE = ROOT / "data/processed/dataset.json"
OVERRIDE_FILE = DATA_DIR / "user_import.json"

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 31536000
app.secret_key = os.environ.get("SECRET_KEY", "sdg7b1-dev-key")

_lock = threading.Lock()
_cache = {}


# ------------------------------------------------------------------ 資料層
def _load_overrides():
    try:
        return json.loads(OVERRIDE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def build_dataset():
    base = json.loads(BASE_FILE.read_text(encoding="utf-8"))
    idx = {(r["iso"], r["year"]): r for r in base["records"]}
    isos = {c["iso"] for c in base["countries"]}
    imported = 0
    for o in _load_overrides():
        if o.get("iso") not in isos:
            continue
        key = (o["iso"], o["year"])
        rec = idx.get(key)
        if rec is None:
            rec = {"iso": o["iso"], "year": o["year"], "pop": None, "cap_mw": {}, "gen_twh": {},
                   "cap_src": "使用者匯入 Excel", "pop_src": "使用者匯入 Excel",
                   "irena_cap_share": None, "irena_gen_share": None}
            idx[key] = rec
        if o.get("pop") is not None:
            rec["pop"] = o["pop"]; rec["pop_src"] = "使用者匯入 Excel"
        if o.get("cap_mw"):
            rec["cap_mw"].update(o["cap_mw"]); rec["cap_src"] = "使用者匯入 Excel（覆蓋）"
        if o.get("gen_twh"):
            rec["gen_twh"].update(o["gen_twh"])
        rec["imported"] = True
        imported += 1
    recs = [derive(r) for r in idx.values()]
    recs.sort(key=lambda r: (r["iso"], r["year"]))
    base["records"] = recs
    base["years"] = sorted({r["year"] for r in recs})
    base["tech"] = tech_meta()
    base["imported_rows"] = imported
    return base


def dataset():
    with _lock:
        if "ds" not in _cache:
            ds = build_dataset()
            payload = json.dumps(ds, ensure_ascii=False, separators=(",", ":"))
            _cache["ds"] = ds
            _cache["json"] = payload
            _cache["etag"] = hashlib.md5(payload.encode()).hexdigest()[:10]
        return _cache["ds"]


def invalidate():
    with _lock:
        _cache.clear()


def dataset_json():
    dataset()
    return _cache["json"].replace("</", "<\\/")


def asset_v(name):
    try:
        return int((ROOT / "static" / name).stat().st_mtime)
    except OSError:
        return 0


@app.context_processor
def inject():
    ds = dataset()
    return {"dataset_json": dataset_json(), "asset_v": asset_v, "countries": ds["countries"],
            "years": ds["years"], "etag": _cache["etag"], "imported_rows": ds["imported_rows"]}


@app.after_request
def speed(resp):
    # 動態頁 gzip；靜態檔長快取（網址帶版本參數）
    if (resp.status_code == 200 and not resp.direct_passthrough and resp.mimetype in
            ("text/html", "application/json") and "gzip" in request.headers.get("Accept-Encoding", "")
            and len(resp.get_data()) > 1024):
        resp.set_data(gzip.compress(resp.get_data(), 6))
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Vary"] = "Accept-Encoding"
    return resp


# ------------------------------------------------------------------ 頁面
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/country/<iso>")
def country(iso):
    iso = iso.upper()
    c = next((c for c in dataset()["countries"] if c["iso"] == iso), None)
    if not c:
        abort(404)
    return render_template("country.html", c=c)


@app.route("/data")
def data_page():
    return render_template("data.html", tech=tech_meta())


@app.route("/healthz")
def healthz():
    return "ok"


@app.errorhandler(404)
def nf(_):
    return render_template("404.html"), 404


# ------------------------------------------------------------------ Excel 匯出
HEAD_FILL = PatternFill("solid", fgColor="B5603C")
HEAD_FONT = Font(bold=True, color="FFFFFF", size=12)


def _sheet(wb, title, header, rows, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(header)
    for r in rows:
        ws.append(r)
    for c in ws[1]:
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 34
    for i, h in enumerate(header, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(26, len(str(h)) * 1.6))
    ws.freeze_panes = "C2"
    return ws


def _selected():
    ds = dataset()
    isos = [s for s in request.args.get("c", "").upper().split(",") if s]
    valid = [c["iso"] for c in ds["countries"]]
    isos = [i for i in isos if i in valid] or valid
    try:
        y0 = int(request.args.get("y0", ds["years"][0])); y1 = int(request.args.get("y1", ds["years"][-1]))
    except ValueError:
        y0, y1 = ds["years"][0], ds["years"][-1]
    names = {c["iso"]: c for c in ds["countries"]}
    recs = [r for r in ds["records"] if r["iso"] in isos and y0 <= r["year"] <= y1]
    recs.sort(key=lambda r: (valid.index(r["iso"]), r["year"]))
    return ds, names, recs


def _n(v):
    return None if v is None else v


@app.route("/export.xlsx")
def export_xlsx():
    ds, names, recs = _selected()
    wb = Workbook()
    nm = lambda r: (names[r["iso"]]["zh"], names[r["iso"]]["en"], r["iso"], r["year"])
    re_t = [t for t in TECH if t[3] == "re"]
    nre_t = [t for t in TECH if t[3] == "nre"]

    # 1 彙整
    rows = [[*nm(r), _n(r["pop"]), _n(r["cap_re_mw"]), _n(r["wpc"]), _n(r["cap_nre_mw"]), _n(r["cap_total_mw"]),
             _n(r["cap_re_share"]), _n(r["gen_re_twh"]), _n(r["gen_nre_twh"]), _n(r["gen_re_share"]),
             _n(r["irena_cap_share"]), _n(r["irena_gen_share"])] for r in recs]
    _sheet(wb, "SDG7b1彙整", ["國家", "English", "ISO3", "年", "人口", "再生能源裝置容量合計(MW)",
                              "SDG 7.b.1 再生能源(W/人)", "非再生裝置容量(MW)", "總裝置容量(MW)", "再生占裝置容量(%)",
                              "再生發電量(TWh)", "非再生發電量(TWh)", "再生占發電量(%)",
                              "IRENA再生占比-容量(%)", "IRENA再生占比-發電(%)"], rows, first=True)

    # 2 再生能源分項
    hdr = ["國家", "English", "ISO3", "年", "人口"]
    for t in re_t:
        hdr += [f"{t[1]} 容量(MW)", f"{t[1]} (W/人)"]
    hdr += [f"{t[1]} 發電(TWh)" for t in re_t if t[6]]
    rows = []
    for r in recs:
        row = [*nm(r), _n(r["pop"])]
        for t in re_t:
            v = r["cap_mw"].get(t[0])
            row += [_n(v), None if v is None or not r["pop"] else round(v * 1e6 / r["pop"], 2)]
        row += [_n(r["gen_twh"].get(t[0])) for t in re_t if t[6]]
        rows.append(row)
    _sheet(wb, "再生能源分項", hdr, rows)

    # 3 非再生能源 + 占比
    hdr = ["國家", "English", "ISO3", "年"]
    for t in nre_t:
        hdr += [f"{t[1]} 容量(MW)", f"{t[1]} 占總容量(%)"]
    for t in nre_t:
        if t[6]:
            hdr += [f"{t[1]} 發電(TWh)", f"{t[1]} 占總發電(%)"]
    rows = []
    for r in recs:
        row = [*nm(r)]
        for t in nre_t:
            v = r["cap_mw"].get(t[0]); T = r["cap_total_mw"]
            row += [_n(v), None if v is None or not T else round(v / T * 100, 2)]
        for t in nre_t:
            if t[6]:
                v = r["gen_twh"].get(t[0]); G = r["gen_total_twh"]
                row += [_n(v), None if v is None or not G else round(v / G * 100, 2)]
        rows.append(row)
    _sheet(wb, "非再生能源", hdr, rows)

    # 4 來源
    ws = wb.create_sheet("資料來源與說明")
    lines = ["SDG 7.b.1 再生能源裝置容量（每人瓦特）= 再生能源裝置容量(MW) × 1,000,000 ÷ 人口",
             "再生能源各技術分開列示，「合計」僅用於計算 W/人。",
             "非再生 = 燃煤、燃氣、燃油／其他化石、核能（台灣另含抽蓄水力，依能源署分類不列入再生能源）。", ""]
    lines += [f"{k}：{v}" for k, v in ds["sources"].items()]
    lines += ["", "台灣：裝置容量取自經濟部能源署，人口取自內政部戶政司；發電量取自 Ember（未上傳台灣官方發電量檔）。",
              "「—」/空白＝來源檔案內無該項數值，系統不推估。"]
    for ln in lines:
        ws.append([ln])
    ws.column_dimensions["A"].width = 120
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="SDG7b1_再生能源人均瓦特.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ------------------------------------------------------------------ Excel 匯入（整合）
IMPORT_COLS = (["iso", "year", "population"] + [f"cap_{t[0]}_mw" for t in TECH] +
               [f"gen_{t[0]}_twh" for t in TECH if t[6]])


@app.route("/template.xlsx")
def template_xlsx():
    wb = Workbook()
    ws = wb.active; ws.title = "匯入"
    ws.append(IMPORT_COLS)
    ws.append(["TWN", 2025, 23299132] + [None] * (len(IMPORT_COLS) - 3))
    for c in ws[1]:
        c.fill, c.font = HEAD_FILL, HEAD_FONT
    for i in range(1, len(IMPORT_COLS) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 18
    ws2 = wb.create_sheet("說明")
    for ln in ["iso：ISO3 代碼（NOR DEU AUS USA CHN JPN BRA GBR TWN KOR）", "year：西元年",
               "population：人口（人）", "cap_*_mw：裝置容量（MW）", "gen_*_twh：發電量（TWh）",
               "只填有真實來源的欄位；空白欄位不會覆蓋既有資料。範例列的人口僅為格式示範，請刪除或改成您的資料。"]:
        ws2.append([ln])
    ws2.column_dimensions["A"].width = 100
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="匯入範本.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _f(v):
    if v is None or v == "":
        return None
    try:
        f = float(str(v).replace(",", ""))
        return f if f >= 0 else "neg"
    except ValueError:
        return "bad"


@app.route("/import", methods=["POST"])
def import_xlsx():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith((".xlsx", ".xlsm")):
        flash("請選擇 .xlsx 檔案。", "warn"); return redirect(url_for("data_page"))
    try:
        wb = load_workbook(f, data_only=True, read_only=True)
        ws = wb["匯入"] if "匯入" in wb.sheetnames else wb.worksheets[0]
        rows = list(ws.iter_rows(values_only=True))
    except Exception:
        flash("無法讀取這個 Excel 檔，請用「匯入範本」的格式另存為 .xlsx。", "warn")
        return redirect(url_for("data_page"))
    if not rows:
        flash("檔案是空的。", "warn"); return redirect(url_for("data_page"))
    head = [str(h).strip().lower() if h is not None else "" for h in rows[0]]
    isos = {c["iso"] for c in dataset()["countries"]}
    keep, skipped = _load_overrides(), []
    new = {}
    for n, row in enumerate(rows[1:], start=2):
        d = dict(zip(head, row))
        iso = str(d.get("iso") or "").strip().upper()
        try:
            year = int(float(d.get("year")))
        except (TypeError, ValueError):
            if any(v is not None for v in row): skipped.append(f"第{n}列：年份無法辨識")
            continue
        if iso not in isos:
            skipped.append(f"第{n}列：國家代碼「{iso}」不在清單"); continue
        if not 1990 <= year <= 2100:
            skipped.append(f"第{n}列：年份 {year} 不合理"); continue
        o = {"iso": iso, "year": year, "cap_mw": {}, "gen_twh": {}}
        bad = False
        p = _f(d.get("population"))
        if p in ("bad", "neg") or p == 0: bad = True
        elif p is not None: o["pop"] = p
        for t in TECH:
            v = _f(d.get(f"cap_{t[0]}_mw"))
            if v in ("bad", "neg"): bad = True
            elif v is not None: o["cap_mw"][t[0]] = v
            if t[6]:
                v = _f(d.get(f"gen_{t[0]}_twh"))
                if v in ("bad", "neg"): bad = True
                elif v is not None: o["gen_twh"][t[0]] = v
        if bad:
            skipped.append(f"第{n}列：有非數字或負數欄位，整列略過"); continue
        if o.get("pop") is None and not o["cap_mw"] and not o["gen_twh"]:
            continue
        new[(iso, year)] = o
    merged = {(o["iso"], o["year"]): o for o in keep}
    merged.update(new)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OVERRIDE_FILE.write_text(json.dumps(list(merged.values()), ensure_ascii=False), encoding="utf-8")
    invalidate()
    flash(f"已整合 {len(new)} 列資料。" + (f" 另有 {len(skipped)} 列略過：" + "；".join(skipped[:6]) if skipped else ""),
          "ok" if new else "warn")
    return redirect(url_for("data_page"))


@app.route("/reset-import", methods=["POST"])
def reset_import():
    try:
        OVERRIDE_FILE.unlink()
    except FileNotFoundError:
        pass
    invalidate()
    flash("已清除匯入資料，回到原始來源檔數據。", "ok")
    return redirect(url_for("data_page"))


@app.route("/api/data.json")
def api_data():
    dataset()
    resp = Response(_cache["json"], mimetype="application/json")
    resp.headers["ETag"] = _cache["etag"]
    resp.headers["Cache-Control"] = "no-cache"
    return resp.make_conditional(request)


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
