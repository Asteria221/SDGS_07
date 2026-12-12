"""由使用者提供的原始檔產生 data/processed/dataset.json（只讀檔、不連網、不估算）。
來源：
  Ember 年度發電/裝置容量  data/raw/ember_yearly_global.csv
  IRENA RESHARE（再生占比） data/raw/irena_reshare.xlsx
  世界銀行 SP.POP.TOTL      data/raw/worldbank_sp_pop_totl.zip
  台灣 經濟部能源署裝置容量 data/raw/taiwan_capacity_moea.csv   （單位：千瓩 = MW）
  台灣 內政部戶政司人口數   data/raw/taiwan_population_moi.ods
"""
import io, json, zipfile, sys
from pathlib import Path
import pandas as pd
from calc import derive

RAW = Path(__file__).parent / "data/raw"
OUT = Path(__file__).parent / "data/processed/dataset.json"
YEARS = list(range(2018, 2026))
COUNTRIES = [  # iso3, 中文, English, Ember Area, RESHARE Area(None=無此國家別資料), WB code
    ("NOR", "挪威", "Norway", "Norway", "Norway"),
    ("DEU", "德國", "Germany", "Germany", "Germany"),
    ("AUS", "澳洲", "Australia", "Australia", "Australia"),
    ("USA", "美國", "United States", "United States", None),
    ("CHN", "中國", "China", "China", "China"),
    ("JPN", "日本", "Japan", "Japan", "Japan"),
    ("BRA", "巴西", "Brazil", "Brazil", "Brazil"),
    ("GBR", "英國", "United Kingdom", "United Kingdom", None),
    ("TWN", "台灣", "Taiwan", "Taiwan", None),
    ("KOR", "韓國", "South Korea", "South Korea", "Korea Rep"),
]
warnings = []

def num(v):
    try:
        f = float(v)
        return None if f != f else f
    except Exception:
        return None

# ---------- Ember ----------
em = pd.read_csv(RAW / "ember_yearly_global.csv", encoding="utf-8-sig")
em = em[em["Year"].isin(YEARS)]
SRC = {"Wind": "wind", "Hydro": "hydro", "Solar": "solar", "Bioenergy": "bio", "Other renewables": "other_re",
       "Coal": "coal", "Gas": "gas", "Nuclear": "nuclear", "Other fossil": "oil_other"}

# ---------- World Bank ----------
z = zipfile.ZipFile(RAW / "worldbank_sp_pop_totl.zip")
wbname = [n for n in z.namelist() if n.startswith("API_") and n.endswith(".csv")][0]
wb = pd.read_csv(io.BytesIO(z.read(wbname)), skiprows=4).set_index("Country Code")

# ---------- IRENA RESHARE ----------
rs = pd.read_excel(RAW / "irena_reshare.xlsx", header=None, skiprows=2)
rs.columns = ["Area", "Indicator", "Year", "Value"]
rs[["Area", "Indicator"]] = rs[["Area", "Indicator"]].ffill()
rs = rs.dropna(subset=["Year"])
rs["Year"] = rs["Year"].astype(int)

# ---------- Taiwan ----------
tw = pd.read_csv(RAW / "taiwan_capacity_moea.csv", encoding="utf-8-sig").set_index("西元年")
tp = pd.read_excel(RAW / "taiwan_population_moi.ods", engine="odf", header=None)
tpop = {}
for _, r in tp.iterrows():
    y = num(r[1])
    if y and 1900 < y < 2100:
        tpop[int(y)] = num(r[6])

def col(c):
    return tw[c + "_全國(統計數值)"]

records = []
for iso, zh, en, ember_area, rs_area in COUNTRIES:
    for y in YEARS:
        e = em[(em["ISO 3 code"] == iso) & (em["Year"] == y)]
        gen, cap = {}, {}
        for _, r in e.iterrows():
            k = SRC.get(r["Electricity source"])
            if k and not r["Is aggregated source"]:
                gen[k] = num(r["Generation (TWh)"])
                c = num(r["Capacity (GW)"])
                cap[k] = None if c is None else round(c * 1000, 3)  # GW -> MW
        tot_gen = e[e["Electricity source"] == "Total generation"]["Generation (TWh)"]
        tot_gen = num(tot_gen.iloc[0]) if len(tot_gen) else None
        rec = {"iso": iso, "year": y, "gen_twh": gen}
        if iso == "TWN":
            # 容量：經濟部能源署全國資料（MW）；人口：內政部戶政司
            cap = {
                "wind": col("再生能源_風力")[y], "hydro": col("再生能源_慣常水力")[y],
                "solar": col("再生能源_太陽光電")[y], "bio": col("再生能源_生質能")[y],
                "geo": col("再生能源_地熱")[y], "waste": col("再生能源_廢棄物")[y],
                "coal": col("火力_燃煤")[y], "gas": col("火力_燃氣")[y], "oil_other": col("火力_燃油")[y],
                "nuclear": col("核能")[y], "pumped": col("抽蓄水力")[y],
            }
            cap = {k: round(float(v), 3) for k, v in cap.items()}
            rec["pop"] = tpop.get(y)
            rec["cap_src"] = "經濟部能源署「發電裝置容量年資料(2025)」全國"
            rec["pop_src"] = "內政部戶政司「歷年村里鄰戶口數」"
        else:
            rec["pop"] = num(wb.loc[iso, str(y)])
            rec["cap_src"] = "Ember 年度電力資料（裝置容量 GW 換算 MW）"
            rec["pop_src"] = "世界銀行 SP.POP.TOTL"
        rec["cap_mw"] = cap
        derive(rec)
        # IRENA RESHARE（僅 RESHARE 檔案內有該國家別者）
        for ind, key in (("RE share of electricity capacity (%)", "irena_cap_share"),
                         ("RE share of electricity generation (%)", "irena_gen_share")):
            rec[key] = None
            if rs_area:
                s = rs[(rs.Area == rs_area) & (rs.Indicator == ind) & (rs.Year == y)]["Value"]
                if len(s): rec[key] = num(s.iloc[0])
        # 檢查（僅警告，不阻擋）
        if not gen: warnings.append(f"{iso} {y}: 無 Ember 發電資料")
        if rec["pop"] is None: warnings.append(f"{iso} {y}: 無人口資料")
        if rec["cap_re_mw"] is None: warnings.append(f"{iso} {y}: 無再生能源裝置容量")
        records.append(rec)

data = {
    "years": YEARS,
    "countries": [{"iso": i, "zh": z_, "en": e_} for i, z_, e_, *_ in COUNTRIES],
    "records": records,
    "sources": {
        "ember": "Ember Yearly Electricity Data（發電量 TWh、非台灣國家之裝置容量 GW）",
        "irena": "IRENA RESHARE 再生能源占比（%）；檔案內無美國、英國、台灣國家別資料",
        "wb": "World Bank Open Data — SP.POP.TOTL（台灣以外 9 國人口）",
        "moea": "經濟部能源署 發電裝置容量年資料(2025)（台灣裝置容量，千瓩＝MW）",
        "moi": "內政部戶政司 歷年村里鄰戶口數（台灣人口）",
    },
    "warnings": warnings,
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("records:", len(records), "warnings:", len(warnings))
for w in warnings: print(" -", w)
