"""Cuadro de mando del diagnóstico energético.

Uso:
    streamlit run app/streamlit_app.py
    DIAG_DATOS=sintetico streamlit run app/streamlit_app.py   # con los datos de ejemplo
"""
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
if "DIAG_DATOS" not in os.environ and not (RAIZ / "data" / "real_local" / "procesado").exists():
    os.environ["DIAG_DATOS"] = "sintetico"
import analisis as a  # noqa: E402

st.set_page_config(page_title="Diagnóstico energético", page_icon="⚡", layout="wide")
COL = {"P1": "#bc4b51", "P2": "#f4a259", "P3": "#2a9d8f", "azul": "#2a6f97", "gris": "#8d99ae", "sol": "#ffd166"}
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


@st.cache_data
def datos():
    return a.calcular()


def eur(x):
    return f"{x:,.0f} €".replace(",", ".")


r = datos()
s, f, c = r["resumen"], r["resumen"]["facturas"], r["resumen"]["consumo"]
luz, gas, curva = r["luz"], r["gas"], r["curva"]

st.title("⚡ Diagnóstico energético de una vivienda")
st.caption(f"Datos: `{os.environ.get('DIAG_DATOS', 'real_local')}` · {c['dias']} días de curva horaria · "
           f"{len(luz)} facturas de luz y {len(gas)} de gas")
if os.environ.get("DIAG_DATOS") == "sintetico":
    st.info("Demo con datos sintéticos: misma estructura que un caso real, pero las cifras no son de ninguna vivienda. "
            "Código en [GitHub](https://github.com/Carlossmartins1/diagnostico-energetico-vivienda).")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Luz al año", eur(f["luz_eur_anio"]), f"{f['luz_kwh_anio']} kWh", delta_color="off")
k2.metric("Gas al año", eur(f["gas_eur_anio"]), f"{f['gas_kwh_anio']} kWh", delta_color="off")
k3.metric("Consumo base", f"{c['base_w']} W", f"{c['base_pct']} % de la luz", delta_color="off")
k4.metric("Ahorro sin invertir", eur(s["ahorro_sin_inversion_eur_anio"]), "al año")

t_med, t_fac, t_con, t_tar, t_sol = st.tabs(["Medidas", "Factura", "Consumo", "Tarifas", "Autoconsumo"])

# ------------------------------------------------------------------------------------------
with t_med:
    st.subheader("Medidas ordenadas por plazo de retorno")
    m = r["medidas"].rename(columns={"medida": "Medida", "ahorro_eur_anio": "Ahorro €/año", "inversion_eur": "Inversión €",
                                     "retorno_anios": "Retorno (años)", "nota": "Comentario"})
    st.dataframe(m, hide_index=True, width="stretch")
    fig = px.bar(r["medidas"].sort_values("ahorro_eur_anio"), x="ahorro_eur_anio", y="medida", orientation="h",
                 color=r["medidas"].sort_values("ahorro_eur_anio").inversion_eur.gt(0).map({True: "Con inversión", False: "Sin inversión"}),
                 color_discrete_map={"Sin inversión": COL["P3"], "Con inversión": COL["gris"]},
                 labels={"ahorro_eur_anio": "€/año", "medida": "", "color": ""})
    st.plotly_chart(fig, width="stretch")
    st.info("Las medidas que ahorran kWh se valoran con el precio de la tarifa fija recomendada, "
            "para no contar dos veces el ahorro del cambio de tarifa.")

# ------------------------------------------------------------------------------------------
with t_fac:
    P = a.P
    l = luz.assign(
        mes=luz.fin.dt.strftime("%b %y"),
        Potencia=luz[["importe_potencia_P1", "importe_potencia_P2"]].sum(axis=1),
        Energía=luz[[f"importe_{b}_{p}" for b in ("peaje", "cargos", "energia") for p in P]].sum(axis=1),
        Contador=luz.alquiler_contador,
        Impuestos=luz.impuesto_electricidad + luz.iva,
        precio_energia=luz[[f"importe_energia_{p}" for p in P]].sum(axis=1) / luz.kwh_total,
        precio_total=luz.total / luz.kwh_total,
    )
    c1, c2 = st.columns(2)
    larga = l.melt(id_vars="mes", value_vars=["Potencia", "Energía", "Contador", "Impuestos"], var_name="Concepto", value_name="€")
    c1.plotly_chart(px.bar(larga, x="mes", y="€", color="Concepto", title="Luz: importe por concepto",
                           color_discrete_sequence=[COL["azul"], COL["P2"], COL["gris"], COL["P1"]]), width="stretch")
    fig = go.Figure()
    fig.add_scatter(x=l.mes, y=l.precio_energia, name="Energía (comercializadora)", line_color=COL["P2"])
    fig.add_scatter(x=l.mes, y=l.precio_total, name="Coste total por kWh", line=dict(color=COL["P1"], dash="dash"))
    fig.update_layout(title="Luz: evolución del precio (€/kWh)")
    c2.plotly_chart(fig, width="stretch")

# ------------------------------------------------------------------------------------------
with t_con:
    diario = curva.groupby("fecha").kwh.sum().reset_index()
    diario["media_7d"] = diario.kwh.rolling(7, center=True).mean()
    fig = go.Figure()
    fig.add_scatter(x=diario.fecha, y=diario.kwh, name="Diario", line=dict(color=COL["gris"], width=1))
    fig.add_scatter(x=diario.fecha, y=diario.media_7d, name="Media de 7 días", line=dict(color=COL["azul"], width=3))
    fig.update_layout(title="Consumo diario (kWh)")
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    mapa = curva.assign(dia=curva.fecha.dt.day_of_week).pivot_table(index="dia", columns="hora", values="kwh", aggfunc="mean") * 1000
    c1.plotly_chart(px.imshow(mapa.values, x=list(range(24)), y=DIAS, color_continuous_scale="YlOrRd", aspect="auto",
                              labels={"x": "Hora", "y": "", "color": "Wh"}, title="Consumo medio por hora y día"),
                    width="stretch")
    rep = curva.groupby("periodo").kwh.sum().reset_index()
    c2.plotly_chart(px.pie(rep, names="periodo", values="kwh", color="periodo", color_discrete_map=COL, hole=0.5,
                           title="Reparto por periodo"), width="stretch")

    st.subheader("¿Cuánto me costaría reducir el consumo base?")
    menos_w = st.slider("Vatios que consigo quitar del consumo base", 0, int(c["base_w"]), 20, step=5)
    st.metric("Ahorro con la tarifa actual", eur(menos_w / 10 * c["eur_por_10w"]) + " al año")

# ------------------------------------------------------------------------------------------
with t_tar:
    st.subheader("Coste anual con cada tarifa (precios de los 3 últimos meses)")
    tar = r["tarifas"].copy()
    precio_usuario = st.slider("Prueba una oferta fija: precio de la energía (€/kWh, sin peajes ni cargos)", 0.08, 0.25, 0.14, 0.005)
    # Escala lineal entre las tarifas fijas calculadas
    fijas = tar[tar.tarifa.str.startswith("Fija")].copy()
    fijas["precio"] = fijas.tarifa.str.extract(r"([\d\.]+)").astype(float)
    pendiente = (fijas.eur_anio.iloc[-1] - fijas.eur_anio.iloc[0]) / (fijas.precio.iloc[-1] - fijas.precio.iloc[0])
    coste_usuario = fijas.eur_anio.iloc[0] + pendiente * (precio_usuario - fijas.precio.iloc[0])
    ahorro_usuario = tar.eur_anio.iloc[0] - coste_usuario
    c1, c2 = st.columns(2)
    c1.metric(f"Oferta fija a {precio_usuario:.3f} €/kWh", eur(coste_usuario) + " al año")
    c2.metric("Frente a la tarifa actual", eur(ahorro_usuario) + " al año", delta_color="normal" if ahorro_usuario >= 0 else "inverse")
    st.caption(f"Una oferta fija compensa por debajo de {s['umbral_fija_eur_kwh']:.3f} €/kWh.")
    st.plotly_chart(px.bar(tar, x="eur_anio", y="tarifa", orientation="h", text="eur_anio",
                           labels={"eur_anio": "€/año", "tarifa": ""}, color_discrete_sequence=[COL["azul"]]),
                    width="stretch")
    ind = r["indexada"]
    fig = go.Figure()
    fig.add_scatter(x=ind.factura, y=ind.omie_eur_kwh, name="Mercado OMIE", line_color=COL["azul"])
    fig.add_scatter(x=ind.factura, y=ind.comercializadora_eur_kwh, name="Comercializadora", line_color=COL["P2"], fill="tonexty")
    fig.update_layout(title="Tarifa indexada frente al mercado (€/kWh)")
    st.plotly_chart(fig, width="stretch")
    st.subheader("Gas: tarifa actual frente a la TUR.1")
    st.plotly_chart(px.bar(r["gas_tur"].melt(id_vars="factura", var_name="tarifa", value_name="€"), x="factura", y="€",
                           color="tarifa", barmode="group", color_discrete_sequence=[COL["P2"], COL["P3"]]),
                    width="stretch")

# ------------------------------------------------------------------------------------------
with t_sol:
    sol = r["solar"]
    c1, c2 = st.columns(2)
    esc = c1.selectbox("Instalación", sol.instalacion.unique())
    precio = c2.selectbox("Precio de la luz", sol.precio_luz.unique(), index=1)
    fila = sol[(sol.instalacion == esc) & (sol.precio_luz == precio)].iloc[0]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Produce", f"{fila.produccion_kwh:,.0f} kWh/año".replace(",", "."))
    k2.metric("Aprovecho", f"{fila.autoconsumo_pct:.0f} %")
    k3.metric("Ahorro", eur(fila.ahorro_eur_anio) + "/año")
    k4.metric("Retorno", f"{fila.retorno_anios:.1f} años")
    h = r["solar_horario"][fila.escenario] * 1000
    fig = go.Figure()
    fig.add_scatter(x=h.index, y=h.pv, name="Producción", fill="tozeroy", line_color=COL["sol"])
    fig.add_scatter(x=h.index, y=h.auto, name="Autoconsumo", fill="tozeroy", line_color=COL["P3"])
    fig.add_scatter(x=h.index, y=h.kwh, name="Mi consumo", line=dict(color=COL["azul"], width=3))
    fig.update_layout(title="Día medio (Wh por hora)", xaxis_title="Hora")
    st.plotly_chart(fig, width="stretch")
    st.caption("Producción de PVGIS (año tipo 2023, Madrid). Costes orientativos: 800 € balcón, 2.700 € tejado. "
               "Supuestos en el notebook 04.")

st.divider()
st.caption("No es una auditoría energética oficial (RD 56/2016) ni un certificado de eficiencia energética.")
