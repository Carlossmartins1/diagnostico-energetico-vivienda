"""Exporta las tablas del modelo de Power BI a CSV (UTF-8, coma como separador y punto decimal).

Uso:
    python src/exportar_powerbi.py                     # → data/real_local/powerbi/
    DIAG_DATOS=sintetico python src/exportar_powerbi.py

Después, en Windows: copiar esa carpeta y seguir powerbi/GUIA_POWERBI.md.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import analisis as a  # noqa: E402

P = a.P


def main():
    r = a.calcular()
    salida = a.ruta_datos() / "powerbi"
    salida.mkdir(parents=True, exist_ok=True)
    luz, gas, curva = r["luz"], r["gas"], r["curva"]

    # Dimensión de fechas
    fechas = pd.DataFrame({"fecha": pd.date_range(curva.fecha.min(), curva.fecha.max(), freq="D")})
    fechas["anio"] = fechas.fecha.dt.year
    fechas["mes_num"] = fechas.fecha.dt.month
    fechas["mes"] = fechas.fecha.dt.strftime("%Y-%m")
    fechas["dia_semana_num"] = fechas.fecha.dt.day_of_week + 1
    fechas["dia_semana"] = fechas.dia_semana_num.map(dict(enumerate(["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"], 1)))
    fechas["tipo_dia"] = fechas.dia_semana_num.map(lambda d: "Fin de semana" if d >= 6 else "Laborable")
    fechas["festivo"] = fechas.fecha.isin(a.FESTIVOS)

    # Hechos: consumo horario
    hechos = curva[["fecha", "hora", "kwh", "periodo", "pvpc_2_0td", "omie"]].rename(
        columns={"pvpc_2_0td": "precio_pvpc_eur_kwh", "omie": "precio_omie_eur_kwh"})
    hechos["coste_pvpc_eur"] = hechos.kwh * hechos.precio_pvpc_eur_kwh

    # Facturas de luz en formato ancho y por concepto
    fl = pd.DataFrame({
        "factura": luz.fin.dt.strftime("%Y-%m"), "inicio": luz.inicio, "fin": luz.fin, "dias": luz.dias,
        **{f"kwh_{p}": luz[f"kwh_{p}"] for p in P}, "kwh_total": luz.kwh_total,
        "potencia_eur": luz[["importe_potencia_P1", "importe_potencia_P2"]].sum(axis=1),
        "energia_eur": luz[[f"importe_energia_{p}" for p in P]].sum(axis=1),
        "peajes_cargos_eur": luz[[f"importe_{b}_{p}" for b in ("peaje", "cargos") for p in P]].sum(axis=1),
        "contador_eur": luz.alquiler_contador, "impuesto_electrico_eur": luz.impuesto_electricidad,
        "iva_eur": luz.iva, "iva_pct": luz.iva_pct, "total_eur": luz.total,
    })
    conceptos_luz = fl.melt(id_vars=["factura", "fin"], value_vars=["potencia_eur", "energia_eur", "peajes_cargos_eur", "contador_eur",
                                                                    "impuesto_electrico_eur", "iva_eur"],
                            var_name="concepto", value_name="eur")
    conceptos_luz["concepto"] = conceptos_luz.concepto.map({
        "potencia_eur": "Potencia", "energia_eur": "Energía", "peajes_cargos_eur": "Peajes y cargos",
        "contador_eur": "Contador", "impuesto_electrico_eur": "Impuesto eléctrico", "iva_eur": "IVA"})

    fg = pd.DataFrame({
        "factura": gas.fin.dt.strftime("%Y-%m"), "inicio": gas.inicio, "fin": gas.fin, "dias": gas.dias,
        "m3": gas.m3, "kwh": gas.kwh, "fijo_eur": gas.importe_termino_fijo + gas.alquiler_contador,
        "energia_eur": gas.importe_energia + gas.importe_peaje + gas.impuesto_hidrocarburos + gas.cuota_gts + gas.tasa_cnmc,
        "cargos_puntuales_eur": gas.otros_cargos, "iva_eur": gas.iva, "total_eur": gas.total,
    })

    pot = pd.read_csv(next((a.ruta_datos() / "datadis").glob("Potencias_*.csv")), sep=";", decimal=",")
    pot = pd.DataFrame({"fecha": pd.to_datetime(pot.fechaMaximo), "hora": pot.hora,
                        "kw_max": pot.maximoPotenciaDemandadaKW, "periodo": "P" + pot.periodo.astype(str),
                        "kw_contratada": float(luz.potencia_kw_P1.iloc[-1])})

    perfil_solar = pd.concat(
        [h.reset_index().assign(escenario=esc) for esc, h in r["solar_horario"].items()])
    perfil_solar = perfil_solar.rename(columns={"kwh": "consumo_kwh", "pv": "produccion_kwh", "auto": "autoconsumo_kwh"})

    kpis = []
    for grupo, valores in r["resumen"].items():
        if isinstance(valores, dict):
            for k, v in valores.items():
                if isinstance(v, dict):
                    kpis += [{"indicador": f"{grupo}.{k}.{k2}", "valor": v2} for k2, v2 in v.items()]
                else:
                    kpis.append({"indicador": f"{grupo}.{k}", "valor": v})
        else:
            kpis.append({"indicador": grupo, "valor": valores})

    tablas = {
        "dim_fecha": fechas, "hechos_consumo_horario": hechos, "facturas_luz": fl, "facturas_luz_conceptos": conceptos_luz,
        "facturas_gas": fg, "potencias_max": pot, "tarifas_escenarios": r["tarifas"], "indexada_vs_omie": r["indexada"],
        "gas_tur": r["gas_tur"], "solar_escenarios": r["solar"], "solar_perfil_horario": perfil_solar,
        "medidas": r["medidas"], "kpis": pd.DataFrame(kpis),
    }
    for nombre, df in tablas.items():
        df.to_csv(salida / f"{nombre}.csv", index=False, date_format="%Y-%m-%d", float_format="%.6f", encoding="utf-8")
        print(f"{nombre}.csv: {len(df)} filas")
    print("Carpeta:", salida)


if __name__ == "__main__":
    main()
