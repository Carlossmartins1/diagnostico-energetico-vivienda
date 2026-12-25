"""Cálculos del diagnóstico, compartidos por el notebook 04, el informe, Streamlit y Power BI.

Los notebooks 01–03 explican cada paso; este módulo los reúne para que todos los entregables
usen las mismas cifras.

Carpeta de datos: data/real_local (por defecto) o data/sintetico con DIAG_DATOS=sintetico.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PRECIOS = RAIZ / "data" / "precios"
P = ["P1", "P2", "P3"]
IEE, IVA = 0.0511, 0.21  # impuestos normales de hoy (impuesto eléctrico e IVA)
MARGEN_PVPC = 3.113      # €/kW·año, margen de comercialización del PVPC (supuesto, RD 216/2014)
FESTIVOS = pd.to_datetime(["2026-01-01", "2026-01-06", "2026-05-01", "2026-08-15", "2026-10-12",
                           "2026-11-01", "2026-12-06", "2026-12-08", "2026-12-25"])

# TUR.1 de gas 2026 (sin impuestos). 2T aproximado (prensa), el resto del BOE.
TUR = pd.DataFrame({
    "desde": pd.to_datetime(["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01"]),
    "fijo_mes": [3.93, 3.93, 3.93, 3.83],
    "variable": [0.04259578, 0.0382, 0.04329798, 0.05252590],
})

# Supuestos de autoconsumo (precios orientativos: hay que confirmarlos con presupuestos reales)
SOLAR = {
    "balcon_sur": {"nombre": "Kit de balcón 800 W, orientación sur", "coste": 800, "vida": 20, "compensacion": 0.0},
    "balcon_oeste": {"nombre": "Kit de balcón 800 W, orientación oeste", "coste": 800, "vida": 20, "compensacion": 0.0},
    "tejado_sur": {"nombre": "Tejado 1,5 kWp, sur 30° (hipotético)", "coste": 2700, "vida": 25, "compensacion": 0.05},
}
DEGRADACION, DESCUENTO = 0.005, 0.03
ESCENARIOS_PRECIO = {"Luz un 30 % más barata": 0.7, "Precio actual": 1.0, "Luz un 20 % más cara": 1.2}


def ruta_datos():
    return RAIZ / "data" / os.environ.get("DIAG_DATOS", "real_local")


def cargar_facturas():
    d = ruta_datos() / "procesado"
    luz = pd.read_csv(d / "facturas_luz.csv", parse_dates=["inicio", "fin"])
    gas = pd.read_csv(d / "facturas_gas.csv", parse_dates=["inicio", "fin"])
    return luz, gas


def periodo_2_0td(fecha, hora):
    dow = fecha.dt.day_of_week
    return np.select([(dow >= 5) | fecha.isin(FESTIVOS) | (hora < 8),
                      hora.between(10, 13) | hora.between(18, 21)], ["P3", "P1"], default="P2")


def _precio_horario(nombre):
    s = pd.read_csv(PRECIOS / f"{nombre}.csv")
    t = pd.to_datetime(s["datetime_utc"], utc=True).dt.tz_convert("Europe/Madrid")
    s = pd.DataFrame({"fecha": pd.to_datetime(t.dt.date), "hora": t.dt.hour, nombre: s["eur_mwh"] / 1000})
    return s.groupby(["fecha", "hora"], as_index=False)[nombre].mean()


def cargar_curva():
    c = pd.read_csv(next((ruta_datos() / "datadis").glob("Consumo_*.csv")), sep=";", decimal=",")
    c = c[["fecha", "hora", "consumo_kWh"]].rename(columns={"consumo_kWh": "kwh"})
    c["fecha"] = pd.to_datetime(c["fecha"])
    c["hora"] = c["hora"].str.slice(0, 2).astype(int) - 1
    c["periodo"] = periodo_2_0td(c["fecha"], c["hora"])
    c = c.merge(_precio_horario("pvpc_2_0td"), on=["fecha", "hora"], how="left")
    c = c.merge(_precio_horario("omie"), on=["fecha", "hora"], how="left")
    return c


def precios_periodo(luz):
    """Precio variable de 1 kWh por periodo (última factura) con los impuestos normales de hoy."""
    u = luz.iloc[-1]
    return {p: sum(u[f"precio_{b}_{p}_eur_kwh"] for b in ("energia", "peaje", "cargos")) * (1 + IEE) * (1 + IVA)
            for p in P}


def precios_periodo_fija(luz, precio_energia):
    """Igual que precios_periodo, pero con un precio de energía fijo en todos los periodos."""
    u = luz.iloc[-1]
    return {p: (precio_energia + u[f"precio_peaje_{p}_eur_kwh"] + u[f"precio_cargos_{p}_eur_kwh"]) * (1 + IEE) * (1 + IVA)
            for p in P}


def con_impuestos(base_electricidad, contador):
    return (base_electricidad * (1 + IEE) + contador) * (1 + IVA)


# --------------------------------------------------------------------------------------------
# Factura, consumo y tarifas
# --------------------------------------------------------------------------------------------

def resumen_facturas(luz, gas):
    anual_l = 365 / luz.dias.sum()
    anual_g = 365 / gas.dias.sum()
    return {
        "luz_eur_anio": round(luz.total.sum() * anual_l),
        "luz_kwh_anio": round(luz.kwh_total.sum() * anual_l),
        "gas_eur_anio": round((gas.total.sum() - gas.otros_cargos.sum() * 1.21) * anual_g),
        "gas_kwh_anio": round(gas.kwh.sum() * anual_g),
        "potencia_kw": float(luz.potencia_kw_P1.iloc[-1]),
        "precio_energia_primera": round(luz[[f"importe_energia_{p}" for p in P]].iloc[0].sum() / luz.kwh_total.iloc[0], 3),
        "precio_energia_ultima": round(luz[[f"importe_energia_{p}" for p in P]].iloc[-1].sum() / luz.kwh_total.iloc[-1], 3),
    }


def consumo(curva, precio_p):
    base_w = curva[curva.hora.between(2, 5)].groupby("fecha").kwh.min().median() * 1000
    horas_p = curva.periodo.value_counts(normalize=True)
    precio_base = sum(precio_p[p] * horas_p[p] for p in P)
    dias = curva.fecha.nunique()
    reparto = (curva.groupby("periodo").kwh.sum() / curva.kwh.sum() * 100).round(1).to_dict()
    return {
        "dias": int(dias),
        "kwh_dia": round(curva.kwh.sum() / dias, 2),
        "base_w": round(base_w),
        "base_eur_anio": round(base_w / 1000 * 8760 * precio_base),
        "base_pct": round(base_w / 1000 * 24 * dias / curva.kwh.sum() * 100),
        "eur_por_10w": round(10 / 1000 * 8760 * precio_base),
        "reparto_pct": reparto,
        "kwh_p1_anio": curva.loc[curva.periodo == "P1", "kwh"].sum() * 365 / dias,
    }


def escenarios_tarifa(luz, curva):
    """Coste anual de la luz con cada tarifa, con los precios de los 3 últimos meses."""
    ult3 = luz.tail(3)
    tramo = curva[(curva.fecha >= ult3.inicio.min()) & (curva.fecha <= ult3.fin.max())]
    f = 365 / tramo.fecha.nunique()
    kw = luz.potencia_kw_P1.iloc[-1]
    potencia = ult3[["importe_potencia_P1", "importe_potencia_P2"]].sum().sum() * f
    pc = ult3[[f"importe_{b}_{p}" for b in ("peaje", "cargos") for p in P]].sum().sum() * f
    contador = ult3["alquiler_contador"].sum() * f
    energia_actual = ult3[[f"importe_energia_{p}" for p in P]].sum().sum() * f
    pvpc = (tramo.kwh * tramo.pvpc_2_0td).sum() * f
    kwh = tramo.kwh.sum() * f
    filas = [("Seguir con la indexada actual", con_impuestos(potencia + pc + energia_actual, contador)),
             ("PVPC", con_impuestos(potencia + MARGEN_PVPC * kw + pvpc, contador))]
    filas += [(f"Fija a {x:.2f} €/kWh", con_impuestos(potencia + pc + x * kwh, contador)) for x in (0.12, 0.14, 0.16)]
    t = pd.DataFrame(filas, columns=["tarifa", "eur_anio"]).round(0)
    t["ahorro_eur_anio"] = t.eur_anio.iloc[0] - t.eur_anio
    return t, round(energia_actual / kwh, 3)


def indexada_vs_omie(luz, curva):
    filas = []
    for _, f in luz.iterrows():
        tramo = curva[(curva.fecha >= f.inicio) & (curva.fecha <= f.fin)]
        filas.append({"factura": f.fin.strftime("%Y-%m"),
                      "omie_eur_kwh": (tramo.kwh * tramo.omie).sum() / tramo.kwh.sum(),
                      "comercializadora_eur_kwh": f[[f"importe_energia_{p}" for p in P]].sum() / f.kwh_total})
    t = pd.DataFrame(filas)
    t["margen_eur_kwh"] = t.comercializadora_eur_kwh - t.omie_eur_kwh
    return t.round(4)


def gas_tur(gas):
    filas = []
    for _, f in gas.iterrows():
        dias = pd.date_range(f.inicio, f.fin, freq="D")
        tri = np.searchsorted(TUR.desde.values, dias.values, side="right") - 1
        fijo = sum(TUR.fijo_mes[t] * 12 / 365 for t in tri)
        var = sum(TUR.variable[t] * f.kwh / len(dias) for t in tri)
        filas.append({"factura": f.fin.strftime("%Y-%m"),
                      "actual": f.importe_termino_fijo + f.importe_energia + f.importe_peaje, "tur": fijo + var})
    t = pd.DataFrame(filas)
    ahorro = (t.actual - t.tur).sum() * 365 / gas.dias.sum() * (1 + IVA)
    return t.round(2), round(ahorro)


# --------------------------------------------------------------------------------------------
# Autoconsumo
# --------------------------------------------------------------------------------------------

def _tir(flujos):
    lo, hi = -0.99, 1.0
    van = lambda r: sum(c / (1 + r) ** i for i, c in enumerate(flujos))
    if van(lo) * van(hi) > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if van(lo) * van(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return mid


def solar(curva, precio_p, escenarios=ESCENARIOS_PRECIO):
    """Cruza la producción de PVGIS (año tipo) con mi consumo hora a hora."""
    filas, horario = [], {}
    c = curva.assign(clave=curva.fecha.dt.strftime("%m-%d") + "-" + curva.hora.astype(str))
    c["precio"] = c.periodo.map(precio_p)
    f_anio = 365 / c.fecha.nunique()
    for esc, sup in SOLAR.items():
        pv = pd.read_csv(PRECIOS / f"pvgis_{esc}.csv")
        t = pd.to_datetime(pv["hora_local"], utc=True).dt.tz_convert("Europe/Madrid")
        pv = pd.DataFrame({"clave": t.dt.strftime("%m-%d") + "-" + t.dt.hour.astype(str), "pv": pv.kwh})
        pv = pv.groupby("clave", as_index=False).pv.mean()
        m = c.merge(pv, on="clave", how="left").fillna({"pv": 0})
        m["auto"] = np.minimum(m.kwh, m.pv)
        m["exced"] = m.pv - m.auto
        horario[esc] = m.groupby("hora")[["kwh", "pv", "auto"]].mean()
        produccion = pd.read_csv(PRECIOS / f"pvgis_{esc}.csv").kwh.sum()  # año tipo completo
        auto = m.auto.sum() * f_anio
        for nombre_p, factor in escenarios.items():
            ahorro = ((m.auto * m.precio).sum() * factor + m.exced.sum() * sup["compensacion"]) * f_anio
            flujos = [-sup["coste"]] + [ahorro * (1 - DEGRADACION) ** i for i in range(sup["vida"])]
            van = sum(x / (1 + DESCUENTO) ** i for i, x in enumerate(flujos))
            tir = _tir(flujos)
            filas.append({"escenario": esc, "instalacion": sup["nombre"], "precio_luz": nombre_p,
                          "produccion_kwh": round(produccion), "autoconsumo_kwh": round(auto),
                          "autoconsumo_pct": round(auto / produccion * 100),
                          "cubre_consumo_pct": round(auto / (c.kwh.sum() * f_anio) * 100),
                          "coste_eur": sup["coste"], "ahorro_eur_anio": round(ahorro),
                          "retorno_anios": round(sup["coste"] / ahorro, 1) if ahorro > 0 else None,
                          "van_eur": round(van), "tir_pct": round(tir * 100, 1) if tir is not None else None})
    return pd.DataFrame(filas), horario


# --------------------------------------------------------------------------------------------
# Todo junto
# --------------------------------------------------------------------------------------------

def calcular():
    luz, gas = cargar_facturas()
    curva = cargar_curva()                                  # curva completa: consumo y autoconsumo
    ventana = curva[(curva.fecha >= luz.inicio.min()) & (curva.fecha <= luz.fin.max())].copy()  # = facturas
    precio_p = precios_periodo(luz)
    res = {"facturas": resumen_facturas(luz, gas), "consumo": consumo(curva, precio_p),
           "precio_periodo": {k: round(v, 3) for k, v in precio_p.items()}}
    tarifas, umbral_fija = escenarios_tarifa(luz, ventana)
    res["umbral_fija_eur_kwh"] = umbral_fija
    tabla_gas, ahorro_gas = gas_tur(gas)
    tabla_solar, horario_solar = solar(curva, precio_p)

    mejor_fija = tarifas.loc[tarifas.tarifa == "Fija a 0.14 €/kWh"].iloc[0]
    pvpc = tarifas.loc[tarifas.tarifa == "PVPC"].iloc[0]
    # Las medidas que ahorran kWh se valoran con el precio de la tarifa fija recomendada,
    # para no contar dos veces el ahorro del cambio de tarifa
    precio_fija = precios_periodo_fija(luz, 0.14)
    horas_p = curva.periodo.value_counts(normalize=True)
    eur_10w_fija = round(10 / 1000 * 8760 * sum(precio_fija[p] * horas_p[p] for p in P))
    balcon, _ = solar(curva, precio_fija, {"Tarifa fija 0,14": 1.0})
    balcon = balcon[balcon.escenario == "balcon_sur"].iloc[0]
    res["precio_periodo_fija"] = {k: round(v, 3) for k, v in precio_fija.items()}
    medidas = pd.DataFrame([
        {"medida": "Cambiar la luz a una tarifa fija (ejemplo: 0,14 €/kWh de energía)", "ahorro_eur_anio": mejor_fija.ahorro_eur_anio,
         "inversion_eur": 0, "nota": f"Compensa por debajo de {umbral_fija:.2f} €/kWh. Alternativa: PVPC, {pvpc.ahorro_eur_anio:.0f} €/año.".replace(".", ",", 1)},
        {"medida": "Reducir 20 W el consumo base (aparatos en espera)", "ahorro_eur_anio": 2 * eur_10w_fija,
         "inversion_eur": 15, "nota": "Enchufe medidor y regleta con interruptor. Estimación: depende de lo que se encuentre."},
        {"medida": "Pasar el gas a la TUR.1", "ahorro_eur_anio": ahorro_gas, "inversion_eur": 0,
         "nota": "Trámite con una comercializadora de referencia. Sin permanencia."},
        {"medida": "Programar lavadora y lavavajillas en horas valle (25 % del consumo punta)",
         "ahorro_eur_anio": round(res["consumo"]["kwh_p1_anio"] * 0.25 * (precio_fija["P1"] - precio_fija["P3"])),
         "inversion_eur": 0, "nota": "Ahorro pequeño: con tarifa fija, valle y punta cuestan parecido."},
        {"medida": "Kit solar de balcón de 800 W orientado al sur", "ahorro_eur_anio": balcon.ahorro_eur_anio,
         "inversion_eur": balcon.coste_eur, "nota": "Necesita permiso del casero y de la comunidad. Precio orientativo."},
    ])
    medidas["retorno_anios"] = np.where(medidas.inversion_eur > 0, (medidas.inversion_eur / medidas.ahorro_eur_anio).round(1), 0)
    medidas = medidas.sort_values(["retorno_anios", "ahorro_eur_anio"], ascending=[True, False]).reset_index(drop=True)
    res["ahorro_sin_inversion_eur_anio"] = int(medidas.loc[medidas.inversion_eur == 0, "ahorro_eur_anio"].sum())

    return {"resumen": res, "luz": luz, "gas": gas, "curva": curva, "tarifas": tarifas,
            "indexada": indexada_vs_omie(luz, ventana), "gas_tur": tabla_gas, "solar": tabla_solar,
            "solar_horario": horario_solar, "medidas": medidas}


def guardar(r, carpeta=None):
    """Guarda los resultados en <datos>/resultados/ para el informe, Streamlit y Power BI."""
    carpeta = carpeta or ruta_datos() / "resultados"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "resumen.json").write_text(json.dumps(r["resumen"], ensure_ascii=False, indent=2, default=float))
    for nombre in ("tarifas", "indexada", "gas_tur", "solar", "medidas"):
        r[nombre].to_csv(carpeta / f"{nombre}.csv", index=False)
    return carpeta


if __name__ == "__main__":
    r = calcular()
    print(json.dumps(r["resumen"], ensure_ascii=False, indent=2, default=float))
    print(r["medidas"].to_string(index=False))
    print(r["solar"].to_string(index=False))
    print("Guardado en", guardar(r))
