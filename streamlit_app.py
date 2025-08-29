#######################
# Import libraries
import streamlit as st
import pandas as pd
import altair as alt
import plotly.express as px
from pathlib import Path

#######################
# Page configuration
st.set_page_config(
    page_title="US Population Dashboard",
    page_icon="🏂",
    layout="wide",
    initial_sidebar_state="expanded")

# Altair 5.5+ 권장 API
alt.theme.enable("default")

#######################
# CSS styling
st.markdown("""
<style>

/* 페이지 여백 */
[data-testid="block-container"] {
    padding-left: 2rem;
    padding-right: 2rem;
    padding-top: 1rem;
    padding-bottom: 0rem;
    margin-bottom: -7rem;
}

[data-testid="stVerticalBlock"] {
    padding-left: 0rem;
    padding-right: 0rem;
}

/* ===== KPI 카드(= st.metric): 흰 배경 + 전체 폭 + 세로 간격 ===== */
[data-testid="stMetric"] {
    background-color: #ffffff !important;
    color: #111 !important;
    text-align: center;
    padding: 18px 14px !important;
    border: 1px solid #e5e7eb !important;
    border-radius: 14px !important;
    box-shadow: 0 1px 2px rgba(0,0,0,0.05) !important;
    width: 100% !important;       /* ← 전체 폭 사용 */
    max-width: 100% !important;
    min-width: 0 !important;      /* ← 가로 겹침 방지 */
    margin-bottom: 12px !important; /* ← 세로 간격 */
}

/* 라벨/값이 ... 으로 줄어드는 것 방지 */
[data-testid="stMetricLabel"],
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"] {
  color: #111 !important;
  overflow: visible !important;
  text-overflow: unset !important;
  white-space: nowrap !important;
}

/* 값(숫자) 크기 */
[data-testid="stMetricValue"] {
  font-size: 1.7rem !important;
  line-height: 1.15 !important;
}

[data-testid="stMetricLabel"] {
  display: flex;
  justify-content: center;
  align-items: center;
  color: #666 !important;
  font-weight: 600 !important;
}

/* 델타 아이콘 위치 (옵션) */
[data-testid="stMetricDeltaIcon-Up"],
[data-testid="stMetricDeltaIcon-Down"] {
    position: relative;
    left: 38%;
    transform: translateX(-50%);
}

</style>
""", unsafe_allow_html=True)

#######################
# Load data (robust loader)
def load_csv_robust(preferred="real_data1_202508.csv"):
    candidates = [
        preferred,
        "real_data1.csv",
        "real_data2_202508.csv",
    ]
    encodings = ["cp949", "euc-kr", "utf-8"]
    for fname in candidates:
        if not Path(fname).exists():
            continue
        for enc in encodings:
            try:
                return pd.read_csv(fname, encoding=enc)
            except Exception:
                pass
            try:
                return pd.read_csv(fname, encoding=enc, sep=None, engine="python")
            except Exception:
                pass
    raise FileNotFoundError(
        "데이터 파일을 찾을 수 없습니다. 작업 디렉토리에 'real_data1_202508.csv' 또는 'real_data1.csv'를 두세요."
    )

df_reshaped = load_csv_robust("real_data1_202508.csv")

#######################
# Sidebar
with st.sidebar:
    st.subheader("🔧 Filters")

    def _to_numeric(series):
        return pd.to_numeric(
            series.astype(str)
                  .str.replace(",", "", regex=False)
                  .str.replace(" ", "", regex=False)
                  .str.replace("㎡", "", regex=False)
                  .str.replace("만원", "", regex=False)
                  .str.replace("-", "", regex=False),
            errors="coerce",
        )

    col_map = {
        "ym_col":     ["계약년월","year_month","YM","연월"],
        "date_col":   ["계약일","contract_day","day"],
        "region_col": ["시군구","지역","region","행정구역"],
        "complex_col":["단지명","아파트명","complex","apt_name"],
        "area_col":   ["전용면적(㎡)","전용면적","area_m2","area"],
        "price_col":  ["거래금액(만원)","거래금액","price_10kKRW","price"],
        "type_col":   ["거래유형","거래구분","trade_type","deal_type"],
    }

    def _first_existing(keys):
        for k in keys:
            if k in df_reshaped.columns:
                return k
        return None

    ym_col     = _first_existing(col_map["ym_col"])
    date_col   = _first_existing(col_map["date_col"])
    region_col = _first_existing(col_map["region_col"])
    complex_col= _first_existing(col_map["complex_col"])
    area_col   = _first_existing(col_map["area_col"])
    price_col  = _first_existing(col_map["price_col"])
    type_col   = _first_existing(col_map["type_col"])

    # 파생: 연/연월
    if ym_col:
        ym_series = df_reshaped[ym_col].astype(str).str.replace(r"[^0-9]", "", regex=True)
        year_series = ym_series.str.slice(0, 4)
        df_reshaped["_year"] = pd.to_numeric(year_series, errors="coerce")
        df_reshaped["_ym"]   = pd.to_datetime(ym_series + "01", format="%Y%m%d", errors="coerce")
    else:
        df_reshaped["_year"] = pd.NA
        df_reshaped["_ym"]   = pd.NaT

    # 숫자 전처리
    df_reshaped["_area"]  = _to_numeric(df_reshaped[area_col])  if area_col  else pd.NA
    df_reshaped["_price"] = _to_numeric(df_reshaped[price_col]) if price_col else pd.NA

    # 테마
    theme = st.selectbox(
        "Color theme",
        options=["blues","greens","reds","purples","viridis","plasma"],
        index=0,
        help="지도의 컬러맵 및 차트 색상을 선택합니다."
    )

    # 연도 / 연월
    years = sorted(df_reshaped["_year"].dropna().unique().tolist())
    year_sel = st.multiselect("Year", options=years, default=years[-1:] if years else [])

    if df_reshaped["_ym"].notna().any():
        min_ym, max_ym = df_reshaped["_ym"].min(), df_reshaped["_ym"].max()
        ym_range = st.date_input("Period (Year-Month)",
                                 value=(min_ym.date(), max_ym.date()),
                                 help="연월 범위를 선택합니다.")
    else:
        ym_range = None

    # 지역/단지
    if region_col:
        regions = sorted(df_reshaped[region_col].dropna().unique().tolist())
        region_sel = st.multiselect("Region (시군구)", options=regions, default=[])
    else:
        region_sel = []

    complex_query = st.text_input("단지명(포함 검색)", value="", placeholder="예) 트리마제, 자이, 래미안...")

    # 면적/금액 슬라이더
    area_min = float(pd.to_numeric(df_reshaped["_area"], errors="coerce").min()) if df_reshaped["_area"].notna().any() else 0.0
    area_max = float(pd.to_numeric(df_reshaped["_area"], errors="coerce").max()) if df_reshaped["_area"].notna().any() else 100.0
    area_sel = st.slider("전용면적 (㎡)", min_value=float(round(area_min,1)),
                         max_value=float(round(area_max,1)),
                         value=(float(round(area_min,1)), float(round(area_max,1))), step=0.1)

    price_min = float(pd.to_numeric(df_reshaped["_price"], errors="coerce").min()) if df_reshaped["_price"].notna().any() else 0.0
    price_max = float(pd.to_numeric(df_reshaped["_price"], errors="coerce").max()) if df_reshaped["_price"].notna().any() else 100000.0
    price_sel = st.slider("거래금액 (만원)", min_value=float(int(price_min)),
                          max_value=float(int(price_max)),
                          value=(float(int(price_min)), float(int(price_max))))

    # 거래유형
    if type_col:
        types = sorted(df_reshaped[type_col].dropna().unique().tolist())
        type_sel = st.multiselect("거래유형", options=types, default=types)
    else:
        type_sel = []

    apply_filters = st.button("Apply filters", use_container_width=True)

    st.session_state["filter_params"] = {
        "theme": theme,
        "years": year_sel,
        "ym_range": ym_range,
        "regions": region_sel,
        "complex_query": complex_query,
        "area_sel": area_sel,
        "price_sel": price_sel,
        "type_sel": type_sel,
        "columns": {
            "ym_col": ym_col, "date_col": date_col, "region_col": region_col,
            "complex_col": complex_col, "area_col": area_col,
            "price_col": price_col, "type_col": type_col
        },
        "apply": apply_filters,
    }

#######################
# Plots (optional)

#######################
# Dashboard Main Panel
col = st.columns((1.5, 4.5, 2), gap='medium')

with col[0]:
    st.markdown("### 📊 주요 지표 (KPI)")

    # 필터링
    params = st.session_state.get("filter_params", {})
    df_filtered = df_reshaped.copy()

    if params.get("years"):
        df_filtered = df_filtered[df_filtered["_year"].isin(params["years"])]

    if params.get("ym_range") and df_filtered["_ym"].notna().any():
        start, end = params["ym_range"]
        df_filtered = df_filtered[(df_filtered["_ym"] >= pd.to_datetime(start)) &
                                  (df_filtered["_ym"] <= pd.to_datetime(end))]

    region_col_  = params["columns"].get("region_col")
    complex_col_ = params["columns"].get("complex_col")
    type_col_    = params["columns"].get("type_col")

    if params.get("regions") and region_col_:
        df_filtered = df_filtered[df_filtered[region_col_].isin(params["regions"])]

    if params.get("complex_query") and complex_col_:
        df_filtered = df_filtered[df_filtered[complex_col_].astype(str).str.contains(params["complex_query"], na=False)]

    if params.get("area_sel"):
        a_min, a_max = params["area_sel"]
        df_filtered = df_filtered[(df_filtered["_area"] >= a_min) & (df_filtered["_area"] <= a_max)]

    if params.get("price_sel"):
        p_min, p_max = params["price_sel"]
        df_filtered = df_filtered[(df_filtered["_price"] >= p_min) & (df_filtered["_price"] <= p_max)]

    if params.get("type_sel") and type_col_:
        df_filtered = df_filtered[df_filtered[type_col_].isin(params["type_sel"])]

    # KPI 계산
    total_cnt = len(df_filtered)
    avg_price = df_filtered["_price"].mean() if not df_filtered.empty else 0
    max_price = df_filtered["_price"].max() if not df_filtered.empty else 0
    min_price = df_filtered["_price"].min() if not df_filtered.empty else 0

    # ✅ 가로 겹침 방지: 세로(스택)로 렌더링
    st.metric(label="총 거래 건수",    value=f"{total_cnt:,} 건")
    st.metric(label="최고가 거래(만원)", value=f"{max_price:,.0f}")
    st.metric(label="평균 거래금액(만원)", value=f"{avg_price:,.0f}")
    st.metric(label="최저가 거래(만원)", value=f"{min_price:,.0f}")

with col[1]:
    st.markdown("### 🗺️ 시계열 & 히트맵 시각화")

    params = st.session_state.get("filter_params", {})
    dfv = df_reshaped.copy()

    if params.get("years"):
        dfv = dfv[dfv["_year"].isin(params["years"])]

    if params.get("ym_range") and dfv["_ym"].notna().any():
        start, end = params["ym_range"]
        dfv = dfv[(dfv["_ym"] >= pd.to_datetime(start)) & (dfv["_ym"] <= pd.to_datetime(end))]

    region_col   = params.get("columns", {}).get("region_col")
    complex_col  = params.get("columns", {}).get("complex_col")
    type_col     = params.get("columns", {}).get("type_col")

    if params.get("regions") and region_col:
        dfv = dfv[dfv[region_col].isin(params["regions"])]

    if params.get("complex_query") and complex_col:
        dfv = dfv[dfv[complex_col].astype(str).str.contains(params["complex_query"], na=False)]

    if params.get("area_sel"):
        a_min, a_max = params["area_sel"]
        dfv = dfv[(dfv["_area"] >= a_min) & (dfv["_area"] <= a_max)]

    if params.get("price_sel"):
        p_min, p_max = params["price_sel"]
        dfv = dfv[(dfv["_price"] >= p_min) & (dfv["_price"] <= p_max)]

    if params.get("type_sel") and type_col:
        dfv = dfv[dfv[type_col].isin(params["type_sel"])]

    if dfv["_ym"].notna().any():
        dfv["_ym_str"] = dfv["_ym"].dt.strftime("%Y-%m")
    else:
        dfv["_ym_str"] = "-"

    cmap = params.get("theme", "blues")

    # 1) 월별 거래 추세
    st.markdown("#### 📈 월별 거래 추세")
    if dfv.empty:
        st.info("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        ts = (dfv.groupby("_ym_str", as_index=False)
                .agg(trade_cnt=("_ym_str", "size"),
                     avg_price=("_price", "mean"))
                .sort_values("_ym_str"))
        base = alt.Chart(ts).encode(x=alt.X("_ym_str:N", title="연월", sort=None))
        line_cnt = base.mark_line(point=True).encode(
            y=alt.Y("trade_cnt:Q", title="거래 건수"),
            tooltip=["_ym_str","trade_cnt", alt.Tooltip("avg_price:Q", format=",.0f", title="평균가(만원)")]
        ).properties(height=250)
        line_price = base.mark_line(point=True, strokeDash=[4,3]).encode(
            y=alt.Y("avg_price:Q", title="평균 거래금액(만원)", axis=alt.Axis(titleColor="#999"), scale=alt.Scale(zero=False)),
            tooltip=["_ym_str", alt.Tooltip("avg_price:Q", format=",.0f", title="평균가(만원)")]
        ).properties(height=250)
        st.altair_chart(alt.layer(line_cnt, line_price).resolve_scale(y='independent'), use_container_width=True)

    # 2) 히트맵
    st.markdown("#### 🔥 지역·연월 히트맵")
    heat_metric = st.radio("히트맵 지표 선택", ["평균 거래금액(만원)","거래 건수"], horizontal=True, key="heat_metric")
    if dfv.empty or not region_col:
        st.info("지역(시군구) 컬럼이 없거나 데이터가 없어 히트맵을 표시할 수 없습니다.")
    else:
        topN = 15
        top_regions = dfv[region_col].value_counts().head(topN).index.tolist()
        heat_df = dfv[dfv[region_col].isin(top_regions)].copy()
        if heat_metric == "평균 거래금액(만원)":
            heat_df = heat_df.groupby([region_col,"_ym_str"], as_index=False).agg(value=("_price","mean"))
            tt = "평균가(만원)"
        else:
            heat_df = heat_df.groupby([region_col,"_ym_str"], as_index=False).agg(value=("_ym_str","size"))
            tt = "거래 건수"
        heat = (alt.Chart(heat_df).mark_rect()
                .encode(
                    x=alt.X("_ym_str:N", title="연월", sort=None),
                    y=alt.Y(f"{region_col}:N", title="시군구", sort="-x"),
                    color=alt.Color("value:Q", title=heat_metric, scale=alt.Scale(scheme=cmap)),
                    tooltip=[region_col, "_ym_str", alt.Tooltip("value:Q", format=",.0f", title=tt)]
                ).properties(height=390))
        st.altair_chart(heat, use_container_width=True)

    # 3) 산점도
    st.markdown("#### 📎 면적(㎡) vs 거래금액(만원) 분포")
    if dfv.empty:
        st.info("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        tooltip_cols = []
        if region_col:  tooltip_cols.append(region_col)
        if complex_col: tooltip_cols.append(complex_col)
        tooltip_cols += ["_ym_str"]
        sc = px.scatter(dfv, x="_area", y="_price",
                        hover_data=tooltip_cols,
                        labels={"_area":"전용면적(㎡)","_price":"거래금액(만원)"},
                        height=420)
        sc.update_traces(marker=dict(size=7, opacity=0.6))
        sc.update_layout(margin=dict(l=0, r=0, t=10, b=10))
        st.plotly_chart(sc, use_container_width=True)

with col[2]:
    st.markdown("### 🏆 랭킹 & 상세 테이블")

    params = st.session_state.get("filter_params", {})
    dfw = df_reshaped.copy()

    if params.get("years"):
        dfw = dfw[dfw["_year"].isin(params["years"])]
    if params.get("ym_range") and dfw["_ym"].notna().any():
        start, end = params["ym_range"]
        dfw = dfw[(dfw["_ym"] >= pd.to_datetime(start)) & (dfw["_ym"] <= pd.to_datetime(end))]

    region_col = params.get("columns", {}).get("region_col")
    complex_col= params.get("columns", {}).get("complex_col")
    type_col   = params.get("columns", {}).get("type_col")

    if params.get("regions") and region_col:
        dfw = dfw[dfw[region_col].isin(params["regions"])]
    if params.get("complex_query") and complex_col:
        dfw = dfw[dfw[complex_col].astype(str).str.contains(params["complex_query"], na=False)]
    if params.get("area_sel"):
        a_min, a_max = params["area_sel"]
        dfw = dfw[(dfw["_area"] >= a_min) & (dfw["_area"] <= a_max)]
    if params.get("price_sel"):
        p_min, p_max = params["price_sel"]
        dfw = dfw[(dfw["_price"] >= p_min) & (dfw["_price"] <= p_max)]
    if params.get("type_sel") and type_col:
        dfw = dfw[dfw[type_col].isin(params["type_sel"])]

    if dfw["_ym"].notna().any():
        dfw["_ym_str"] = dfw["_ym"].dt.strftime("%Y-%m")
    else:
        dfw["_ym_str"] = "-"

    cmap = params.get("theme", "blues")

    st.markdown("#### 🥇 Top 랭킹")
    if dfw.empty:
        st.info("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        rank_metric = st.radio("랭킹 지표 선택", ["평균 거래금액(만원)","거래 건수"], horizontal=True, key="rank_metric")

        tab1, tab2 = st.tabs(["지역(시군구) 랭킹", "단지 랭킹"])

        with tab1:
            if region_col:
                if rank_metric == "평균 거래금액(만원)":
                    region_rank = (dfw.groupby(region_col, as_index=False)
                                     .agg(value=("_price","mean"), cnt=("_price","size"))
                                     .sort_values("value", ascending=False)
                                     .head(10))
                    vtitle = "평균가(만원)"
                else:
                    region_rank = (dfw.groupby(region_col, as_index=False)
                                     .agg(value=("_price","size"))
                                     .sort_values("value", ascending=False)
                                     .head(10))
                    vtitle = "거래 건수"
                chart_region = (alt.Chart(region_rank).mark_bar().encode(
                    x=alt.X("value:Q", title=vtitle),
                    y=alt.Y(f"{region_col}:N", sort='-x', title="시군구"),
                    color=alt.Color("value:Q", scale=alt.Scale(scheme=cmap), legend=None),
                    tooltip=[region_col, alt.Tooltip("value:Q", format=",.0f", title=vtitle)]
                ).properties(height=320))
                st.altair_chart(chart_region, use_container_width=True)
            else:
                st.info("지역(시군구) 컬럼이 없어 지역 랭킹을 표시할 수 없습니다.")

        with tab2:
            if complex_col:
                if rank_metric == "평균 거래금액(만원)":
                    complex_rank = (dfw.groupby(complex_col, as_index=False)
                                     .agg(value=("_price","mean"), cnt=("_price","size"))
                                     .sort_values("value", ascending=False)
                                     .head(10))
                    vtitle2 = "평균가(만원)"
                else:
                    complex_rank = (dfw.groupby(complex_col, as_index=False)
                                     .agg(value=("_price","size"))
                                     .sort_values("value", ascending=False)
                                     .head(10))
                    vtitle2 = "거래 건수"
                chart_complex = (alt.Chart(complex_rank).mark_bar().encode(
                    x=alt.X("value:Q", title=vtitle2),
                    y=alt.Y(f"{complex_col}:N", sort='-x', title="단지명"),
                    color=alt.Color("value:Q", scale=alt.Scale(scheme=cmap), legend=None),
                    tooltip=[complex_col, alt.Tooltip("value:Q", format=",.0f", title=vtitle2)]
                ).properties(height=320))
                st.altair_chart(chart_complex, use_container_width=True)
            else:
                st.info("단지명 컬럼이 없어 단지 랭킹을 표시할 수 없습니다.")

    st.markdown("#### 📋 상세 거래 내역")
    if dfw.empty:
        st.info("선택한 조건에 해당하는 데이터가 없습니다.")
    else:
        display_cols = []
        for c in [region_col, complex_col]:
            if c and c in dfw.columns:
                display_cols.append(c)
        for c in ["_ym_str","_area","_price"]:
            if c in dfw.columns:
                display_cols.append(c)

        table = dfw[display_cols].copy()
        if "_price" in table.columns:
            table["_price"] = table["_price"].map(lambda x: f"{x:,.0f}" if pd.notna(x) else "")
        if "_area" in table.columns:
            table["_area"] = table["_area"].map(lambda x: f"{x:,.1f}" if pd.notna(x) else "")
        table = table.rename(columns={"_ym_str":"연월","_area":"전용면적(㎡)","_price":"거래금액(만원)"})
        st.dataframe(table, use_container_width=True, height=360)

        dl_cols = []
        for c in [region_col, complex_col, "_ym_str", "_area", "_price"]:
            if c and c in dfw.columns:
                dl_cols.append(c)
        csv_bytes = (dfw[dl_cols]
                     .rename(columns={"_ym_str":"연월","_area":"전용면적(㎡)","_price":"거래금액(만원)"})
                     .to_csv(index=False).encode("utf-8-sig"))
        st.download_button("CSV 다운로드", data=csv_bytes, file_name="filtered_transactions.csv",
                           mime="text/csv", use_container_width=True)

    with st.expander("ℹ️ About / 데이터 주의사항"):
        st.write(
            "- 데이터 출처: 국토교통부 실거래가 공개시스템\n"
            "- 본 자료는 계약일 기준이며, 신고일 기준 공식통계와 상이할 수 있습니다.\n"
            "- 가격 단위는 **만원**, 면적은 **㎡**입니다.\n"
            "- 필터 조합에 따라 결과가 없을 수 있으며, 이상치/누락치가 포함될 수 있습니다."
        )
