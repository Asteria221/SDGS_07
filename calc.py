"""共用計算：build_data.py 與 app.py 都用同一套，避免兩邊算法不一致。"""

# key, 中文, English, 群組(re=再生 / nre=非再生), 顏色(暖色、低飽和), 有裝置容量, 有發電量
TECH = [
    ("wind",     "風力",        "Wind",             "re",  "#6f9a8a", True,  True),
    ("hydro",    "水力（慣常）", "Hydropower",       "re",  "#5f86a0", True,  True),
    ("solar",    "太陽光電",    "Solar",            "re",  "#d6a23c", True,  True),
    ("bio",      "生質能",      "Bioenergy",        "re",  "#8d6b4b", True,  True),
    ("geo",      "地熱",        "Geothermal",       "re",  "#b8643f", True,  False),
    ("waste",    "廢棄物",      "Waste",            "re",  "#a89683", True,  False),
    ("other_re", "其他再生能源", "Other renewables", "re",  "#c78f7d", True,  True),
    ("coal",     "燃煤",        "Coal",             "nre", "#4b413b", True,  True),
    ("gas",      "燃氣",        "Gas",              "nre", "#9a8574", True,  True),
    ("oil_other","燃油／其他化石","Oil & other fossil","nre","#78584a", True,  True),
    ("nuclear",  "核能",        "Nuclear",          "nre", "#a98aa0", True,  True),
    ("pumped",   "抽蓄水力",    "Pumped storage",   "nre", "#cbbba6", True,  False),
]
RE_KEYS = [t[0] for t in TECH if t[3] == "re"]
NRE_CAP_KEYS = [t[0] for t in TECH if t[3] == "nre"]
NRE_GEN_KEYS = [t[0] for t in TECH if t[3] == "nre" and t[6]]
RE_GEN_KEYS = [t[0] for t in TECH if t[3] == "re" and t[6]]


def tech_meta():
    return [{"key": k, "zh": zh, "en": en, "group": g, "color": c, "cap": cap, "gen": gen}
            for k, zh, en, g, c, cap, gen in TECH]


def _sum(d, keys):
    vals = [d.get(k) for k in keys if d.get(k) is not None]
    return round(sum(vals), 3) if vals else None


def derive(rec):
    """由分項重算：再生合計、非再生合計、W/人、占比。"""
    cap, gen = rec.get("cap_mw") or {}, rec.get("gen_twh") or {}
    rec["cap_re_mw"] = _sum(cap, RE_KEYS)
    rec["cap_nre_mw"] = _sum(cap, NRE_CAP_KEYS)
    parts = [v for v in (rec["cap_re_mw"], rec["cap_nre_mw"]) if v is not None]
    rec["cap_total_mw"] = round(sum(parts), 3) if parts else None
    pop = rec.get("pop")
    rec["wpc"] = round(rec["cap_re_mw"] * 1e6 / pop, 2) if rec["cap_re_mw"] is not None and pop else None
    rec["gen_re_twh"] = _sum(gen, RE_GEN_KEYS)
    rec["gen_nre_twh"] = _sum(gen, NRE_GEN_KEYS)
    gp = [v for v in (rec["gen_re_twh"], rec["gen_nre_twh"]) if v is not None]
    rec["gen_total_twh"] = round(sum(gp), 3) if gp else None
    t = rec["cap_total_mw"]
    rec["cap_re_share"] = round(rec["cap_re_mw"] / t * 100, 2) if t and rec["cap_re_mw"] is not None else None
    g = rec["gen_total_twh"]
    rec["gen_re_share"] = round(rec["gen_re_twh"] / g * 100, 2) if g and rec["gen_re_twh"] is not None else None
    return rec
