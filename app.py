# -*- coding: utf-8 -*-
"""
충청북도 사고다발지역 대시보드 (Streamlit)
Python 3.9+

데이터 로딩 우선순위
  1) ./4. 충청북도_사고다발지역 데이터_20211130.xlsx (시트: 4. 충청북도_사고다발지역 데이터_20211130)
  2) 사용자 업로드 파일 (동일 시트명 자동 탐색)
"""

import io
import os
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import pydeck as pdk

# -------------------------------
# 설정
# -------------------------------
LOCAL_XLSX = "./4. 충청북도_사고다발지역 데이터_20211130.xlsx"
TARGET_SHEET = "4. 충청북도_사고다발지역 데이터_20211130"
PAGE_TITLE = "충청북도 사고다발지역 대시보드"
st.set_page_config(page_title=PAGE_TITLE, layout="wide")

# -------------------------------
# 유틸: 데이터 로딩
# -------------------------------
@st.cache_data(show_spinner=True)
def load_from_local_or_upload(uploaded_file: io.BytesIO | None) -> pd.DataFrame:
    """
    1) 로컬 동일 폴더 엑셀 → 시도
    2) 실패 시 업로드 파일(있다면) → 시도
    """
    # 1) 로컬 파일 우선
    if os.path.exists(LOCAL_XLSX):
        try:
            df = pd.read_excel(LOCAL_XLSX, sheet_name=TARGET_SHEET)
            return df
        except Exception as e:
            st.warning(f"로컬 파일 로딩 실패: {e}")

    # 2) 업로드 파일
    if uploaded_file is not None:
        try:
            # 시트 자동 확인
            xls = pd.ExcelFile(uploaded_file)
            if TARGET_SHEET not in xls.sheet_names:
                st.error(
                    f"업로드 파일에 '{TARGET_SHEET}' 시트를 찾을 수 없습니다. "
                    f"다음 중에서 선택 가능: {', '.join(xls.sheet_names)}"
                )
                st.stop()
            df = pd.read_excel(uploaded_file, sheet_name=TARGET_SHEET)
            return df
        except Exception as e:
            st.error(f"업로드 파일 로딩 실패: {e}")
            st.stop()

    st.info("좌측/상단에서 엑셀 파일을 업로드하거나, 같은 폴더에 원본 파일을 두세요.")
    st.stop()


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """필요한 컬럼이 존재하는지 확인하고, 타입을 정리합니다."""
    needed = [
        "시도명", "시구군명", "읍면동명", "사고종류", "지점명",
        "사고건수", "사상자수", "사망자수", "중상자수", "경상자수", "부상신고자수",
        "경도", "위도", "대상"
    ]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        st.error(f"필수 컬럼이 없습니다: {missing}")
        st.stop()

    num_cols = ["사고건수", "사상자수", "사망자수", "중상자수", "경상자수", "부상신고자수", "경도", "위도"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    # 문자열 컬럼 트리밍
    for c in ["시도명", "시구군명", "읍면동명", "사고종류", "지점명", "대상"]:
        df[c] = df[c].astype(str).str.strip()

    return df


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """사이드바 필터 UI 및 필터 적용"""
    st.sidebar.header("🔎 필터")

    # 대상/사고종류
    targets = sorted([x for x in df["대상"].dropna().unique()])
    sel_targets = st.sidebar.multiselect("대상", targets, default=targets)

    types = sorted([x for x in df["사고종류"].dropna().unique()])
    sel_types = st.sidebar.multiselect("사고종류", types, default=types)

    # 지역 필터 (시군구 → 읍면동)
    cities = sorted([x for x in df["시구군명"].dropna().unique()])
    sel_cities = st.sidebar.multiselect("시구군명", cities, default=cities)

    # 선택된 시군구에 따른 읍면동 후보
    emds = sorted([x for x in df.loc[df["시구군명"].isin(sel_cities), "읍면동명"].dropna().unique()])
    sel_emds = st.sidebar.multiselect("읍면동명", emds, default=emds)

    # 사고건수 범위
    min_cnt = int(np.nanmin(df["사고건수"]))
    max_cnt = int(np.nanmax(df["사고건수"]))
    sel_min, sel_max = st.sidebar.slider("사고건수 범위", min_value=min_cnt, max_value=max_cnt, value=(min_cnt, max_cnt), step=1)

    # Top N
    top_n = st.sidebar.number_input("상위 지역 Top N (시군구)", min_value=3, max_value=30, value=10, step=1)

    # 필터 적용
    q = (
        df["대상"].isin(sel_targets) &
        df["사고종류"].isin(sel_types) &
        df["시구군명"].isin(sel_cities) &
        df["읍면동명"].isin(sel_emds) &
        df["사고건수"].between(sel_min, sel_max)
    )
    fdf = df.loc[q].copy()

    return fdf, top_n


def kpi_cards(df: pd.DataFrame):
    """상단 KPI 카드"""
    c1, c2, c3, c4, c5 = st.columns(5)
    total_acc = int(df["사고건수"].sum())
    total_cas = int(df["사상자수"].sum())
    total_dea = int(df["사망자수"].sum())
    total_ser = int(df["중상자수"].sum())
    total_min = int(df["경상자수"].sum())

    c1.metric("사고건수(합계)", f"{total_acc:,}")
    c2.metric("사상자수(합계)", f"{total_cas:,}")
    c3.metric("사망자수(합계)", f"{total_dea:,}")
    c4.metric("중상자수(합계)", f"{total_ser:,}")
    c5.metric("경상자수(합계)", f"{total_min:,}")


def chart_top_cities(df: pd.DataFrame, top_n: int):
    g = (
        df.groupby("시구군명", as_index=False)["사고건수"]
        .sum()
        .sort_values("사고건수", ascending=False)
        .head(top_n)
    )
    fig = px.bar(
        g,
        x="시구군명", y="사고건수",
        title=f"시군구별 사고건수 상위 Top {top_n}",
        text="사고건수"
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(yaxis_title="사고건수", xaxis_title="시군구명")
    st.plotly_chart(fig, use_container_width=True)


def chart_by_target(df: pd.DataFrame):
    g = df.groupby("대상", as_index=False)[["사고건수", "사상자수", "사망자수"]].sum()
    fig = px.bar(
        g.melt(id_vars="대상", var_name="지표", value_name="건수"),
        x="대상", y="건수", color="지표", barmode="group",
        title="대상별 사고건수/사상자수/사망자수"
    )
    st.plotly_chart(fig, use_container_width=True)


def chart_by_type(df: pd.DataFrame):
    g = df.groupby("사고종류", as_index=False)["사고건수"].sum().sort_values("사고건수", ascending=False)
    fig = px.bar(g, x="사고종류", y="사고건수", title="사고종류별 사고건수", text="사고건수")
    fig.update_traces(textposition="outside")
    st.plotly_chart(fig, use_container_width=True)


def chart_city_target_stacked(df: pd.DataFrame, top_n: int):
    # 시군구 합 기준 상위 N만 표시하여 가독성 확보
    top_cities = (
        df.groupby("시구군명", as_index=False)["사고건수"].sum()
        .sort_values("사고건수", ascending=False)
        .head(top_n)["시구군명"].tolist()
    )
    g = (
        df[df["시구군명"].isin(top_cities)]
        .groupby(["시구군명", "대상"], as_index=False)["사고건수"].sum()
        .sort_values(["사고건수"], ascending=False)
    )

    fig = px.bar(
        g, x="시구군명", y="사고건수", color="대상",
        title=f"시군구×대상 누적막대 (상위 {top_n} 시군구)",
        barmode="stack"
    )
    st.plotly_chart(fig, use_container_width=True)


def deck_map(df: pd.DataFrame):
    """pydeck 지도: 사고건수에 따라 점 크기, 대상에 따라 색상"""
    mdf = df.dropna(subset=["위도", "경도"]).copy()
    if mdf.empty:
        st.info("지도에 표시할 좌표가 없습니다.")
        return

    # 색상 매핑(대상 기준 단순 매핑)
    targets = sorted(mdf["대상"].dropna().unique())
    color_lut = {t: [int(50 + i*150/ max(1, len(targets)-1)), 120, 200] for i, t in enumerate(targets)}
    mdf["color"] = mdf["대상"].map(color_lut)
    mdf["radius"] = (mdf["사고건수"].fillna(0).astype(float).clip(lower=1) ** 0.8) * 200

    midpoint = [float(mdf["위도"].mean()), float(mdf["경도"].mean())]

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=mdf,
        get_position='[경도, 위도]',
        get_fill_color="color",
        get_radius="radius",
        pickable=True,
        opacity=0.6
    )

    tooltip = {
        "html": "<b>{시구군명} {읍면동명}</b><br/>대상: {대상}<br/>사고건수: {사고건수}<br/>{지점명}",
        "style": {"backgroundColor": "rgba(0,0,0,0.7)", "color": "white"}
    }

    view_state = pdk.ViewState(latitude=midpoint[0], longitude=midpoint[1], zoom=9)
    r = pdk.Deck(layers=[layer], initial_view_state=view_state, tooltip=tooltip, map_style="mapbox://styles/mapbox/light-v9")
    st.pydeck_chart(r)


def download_buttons(df_raw: pd.DataFrame, df_filtered: pd.DataFrame):
    st.subheader("📥 데이터 다운로드")

    def to_csv_bytes(dff: pd.DataFrame) -> bytes:
        return dff.to_csv(index=False).encode("utf-8-sig")

    c1, c2 = st.columns(2)
    c1.download_button(
        "원본(시트) 데이터 CSV 다운로드",
        data=to_csv_bytes(df_raw),
        file_name="accident_hotspots_raw.csv",
        mime="text/csv"
    )
    c2.download_button(
        "필터 적용 데이터 CSV 다운로드",
        data=to_csv_bytes(df_filtered),
        file_name="accident_hotspots_filtered.csv",
        mime="text/csv"
    )


# -------------------------------
# 메인
# -------------------------------
def main():
    st.title(PAGE_TITLE)
    st.caption("데이터 출처: 충청북도 사고다발지역 (시트명: 4. 충청북도_사고다발지역 데이터_20211130)")

    uploaded = st.file_uploader("엑셀 파일 업로드(선택) — 같음 폴더에 원본이 있으면 자동 사용", type=["xlsx"])
    df_raw = load_from_local_or_upload(uploaded)
    df_raw = normalize_columns(df_raw)

    st.success(f"데이터 로드 완료: {len(df_raw):,}행 × {df_raw.shape[1]}열")

    # 필터 및 KPI
    fdf, top_n = apply_filters(df_raw)
    st.markdown("### 📊 핵심 지표")
    kpi_cards(fdf)

    # 상단 차트 그리드
    st.markdown("### 📈 주요 차트")
    c1, c2 = st.columns(2)
    with c1:
        chart_top_cities(fdf, top_n=top_n)
    with c2:
        chart_by_target(fdf)

    c3, c4 = st.columns(2)
    with c3:
        chart_by_type(fdf)
    with c4:
        chart_city_target_stacked(fdf, top_n=top_n)

    st.markdown("### 🗺️ 지도 시각화")
    deck_map(fdf)

    # 데이터 미리보기 & 다운로드
    with st.expander("🔍 데이터 미리보기 (필터 적용)"):
        st.dataframe(fdf.head(100), use_container_width=True)

    download_buttons(df_raw, fdf)

    st.markdown("---")
    st.caption("© 사고다발지역 분석 대시보드 • Streamlit")


if __name__ == "__main__":
    main()
