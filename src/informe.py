"""Genera el informe PDF del diagnóstico (informe/informe_diagnostico.pdf).

Uso:
    python src/informe.py                 # con data/real_local
    DIAG_DATOS=sintetico python src/informe.py

Necesita los gráficos de informe/figuras (se crean al ejecutar los notebooks) y Google Chrome
para convertir el HTML en PDF.
"""
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import analisis as a  # noqa: E402

RAIZ = a.RAIZ
FIG = RAIZ / "informe" / ("figuras" if os.environ.get("DIAG_DATOS", "real_local") == "real_local" else "figuras_sintetico")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def eur(x):
    return f"{x:,.0f} €".replace(",", ".")


def num(x, dec=2):
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tabla(df, columnas, formatos):
    filas = "".join(
        "<tr>" + "".join(f"<td>{formatos.get(c, str)(r[c])}</td>" for c in columnas) + "</tr>"
        for _, r in df.iterrows())
    return f"<table><tr>{''.join(f'<th>{t}</th>' for t in columnas.values())}</tr>{filas}</table>"


def html(r):
    s, f, c = r["resumen"], r["resumen"]["facturas"], r["resumen"]["consumo"]
    med = r["medidas"]
    tar = r["tarifas"]
    sol = r["solar"]
    bal = sol[(sol.escenario == "balcon_sur") & (sol.precio_luz == "Precio actual")].iloc[0]
    img = lambda n: f'<img src="{(FIG / n).as_uri()}">'
    medidas_html = tabla(
        med, {"medida": "Medida", "ahorro_eur_anio": "Ahorro al año", "inversion_eur": "Inversión", "retorno_anios": "Retorno", "nota": "Comentario"},
        {"ahorro_eur_anio": eur, "inversion_eur": lambda x: eur(x) if x else "—",
         "retorno_anios": lambda x: "Inmediato" if x == 0 else f"{num(x, 1)} años"})
    tarifas_html = tabla(tar, {"tarifa": "Tarifa", "eur_anio": "Coste al año", "ahorro_eur_anio": "Ahorro"},
                         {"eur_anio": eur, "ahorro_eur_anio": lambda x: eur(x) if x else "—",
                          "tarifa": lambda t: t.replace(".", ",")})
    solar_html = tabla(sol[sol.precio_luz == "Precio actual"],
                       {"instalacion": "Instalación", "produccion_kwh": "Produce (kWh/año)", "autoconsumo_pct": "Aprovecho",
                        "ahorro_eur_anio": "Ahorro al año", "retorno_anios": "Retorno"},
                       {"autoconsumo_pct": lambda x: f"{x:.0f} %", "ahorro_eur_anio": eur,
                        "retorno_anios": lambda x: f"{num(x, 1)} años", "produccion_kwh": lambda x: f"{x:,.0f}".replace(",", ".")})
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Diagnóstico energético</title>
<style>
@page {{ size: A4; margin: 16mm 16mm 18mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; color: #1d2a33; font-size: 10pt; line-height: 1.45; margin: 0; }}
.page {{ page-break-after: always; }} .page:last-child {{ page-break-after: auto; }}
.eyebrow {{ font-size: 8.5pt; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #6b7a84; margin: 0 0 4px; }}
h1 {{ font-size: 22pt; margin: 0 0 6px; letter-spacing: -.01em; }}
h2 {{ font-size: 14pt; margin: 0 0 8px; }}
h3 {{ font-size: 11pt; margin: 14px 0 4px; }}
p {{ margin: 0 0 8px; }} ul {{ margin: 0 0 8px; padding-left: 18px; }} li {{ margin-bottom: 3px; }}
.lead {{ font-size: 11pt; color: #3b4a54; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 14px 0; }}
.kpi {{ background: #f3f6f8; border-radius: 8px; padding: 10px 12px; }}
.kpi b {{ display: block; font-size: 17pt; color: #0f2b3a; }} .kpi span {{ font-size: 8.5pt; color: #5b6a74; }}
.kpi.verde {{ background: #e6f4f1; }} .kpi.verde b {{ color: #1a7f5a; }}
table {{ width: 100%; border-collapse: collapse; font-size: 9pt; margin: 6px 0 10px; }}
th, td {{ text-align: left; padding: 5px 7px; border-bottom: 1px solid #e3e7ea; vertical-align: top; }}
th {{ font-size: 7.5pt; text-transform: uppercase; letter-spacing: .05em; color: #6b7a84; }}
img {{ width: 100%; margin: 4px 0 8px; }}
.dos {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
.nota {{ font-size: 8.5pt; color: #5b6a74; border-left: 3px solid #ffd166; padding: 6px 10px; background: #fffaf0; margin-top: 8px; }}
</style></head><body>

<section class="page">
  <p class="eyebrow">Diagnóstico energético con datos · {date.today():%d/%m/%Y}</p>
  <h1>Diagnóstico energético de una vivienda</h1>
  <p class="lead">Piso de alquiler en la Comunidad de Madrid. Luz con tarifa 2.0TD de {num(f['potencia_kw'], 1)} kW, indexada al mercado; gas para cocina y agua caliente. Análisis de {c['dias']} días de consumo hora a hora y de todas las facturas del periodo.</p>
  <div class="kpis">
    <div class="kpi"><b>{eur(f['luz_eur_anio'])}</b><span>luz al año</span></div>
    <div class="kpi"><b>{eur(f['gas_eur_anio'])}</b><span>gas al año</span></div>
    <div class="kpi"><b>{num(c['kwh_dia'], 1)} kWh</b><span>de luz al día</span></div>
    <div class="kpi verde"><b>{eur(s['ahorro_sin_inversion_eur_anio'])}</b><span>de ahorro al año sin invertir nada</span></div>
  </div>
  <h2>Medidas, ordenadas por plazo de retorno</h2>
  {medidas_html}
  <p class="nota">Las medidas que ahorran kWh (consumo base, horario y placas) están valoradas con el precio de la tarifa fija recomendada, para no contar dos veces el ahorro del cambio de tarifa. Las tarifas fijas son ejemplos de precio: antes de cambiar, hay que comparar ofertas reales en el comparador de la CNMC.</p>
</section>

<section class="page">
  <p class="eyebrow">1 · La factura</p>
  <h2>El precio de la energía se ha multiplicado por {num(f['precio_energia_ultima'] / f['precio_energia_primera'], 1)}</h2>
  <p>La tarifa sigue al mercado mayorista: el precio de la energía pasó de {num(f['precio_energia_primera'], 3)} €/kWh en la primera factura a {num(f['precio_energia_ultima'], 3)} €/kWh en la última. Además, en junio terminaron las rebajas temporales de impuestos (IVA del 10 % al 21 % e impuesto eléctrico del 0,5 % al 5,11 %).</p>
  {img("01_luz_precio.png")}
  {img("01_luz_conceptos.png")}
  <p><b>Potencia contratada:</b> {num(f['potencia_kw'], 1)} kW, bien ajustada. El pico más alto del año rozó los 3,6 kW, así que bajarla ahorraría poco y haría saltar el limitador.</p>
</section>

<section class="page">
  <p class="eyebrow">2 · El consumo</p>
  <h2>El {c['base_pct']} % de la luz se va en el consumo base</h2>
  <p>La vivienda consume unos {c['base_w']} W de forma continua, también de noche: frigorífico, router y aparatos en espera. Al año son unos {eur(c['base_eur_anio'])}, y cada 10 W menos ahorran unos {eur(c['eur_por_10w'])} al año con la tarifa actual.</p>
  {img("02_mapa_calor.png")}
  {img("02_perfil_dia.png")}
  <p>El {num(c['reparto_pct']['P3'], 0)} % del consumo ya cae en horas valle. Entre semana casi no hay consumo de 8 a 14 h, hay un pico a las 15 h y otro tramo alto de 20 a 24 h.</p>
</section>

<section class="page">
  <p class="eyebrow">3 · Las tarifas</p>
  <h2>Con los precios de ahora, una tarifa fija ahorraría unos {eur(tar.loc[tar.tarifa == 'Fija a 0.14 €/kWh', 'ahorro_eur_anio'].iloc[0])} al año</h2>
  <p>Coste anual de la luz con cada tarifa si el mercado sigue como en los tres últimos meses. Una tarifa fija compensa mientras su precio de energía baje de {num(s['umbral_fija_eur_kwh'], 2)} €/kWh (sin peajes ni cargos).</p>
  {tarifas_html}
  <div class="dos">{img("03_indexada_vs_omie.png")}{img("03_actual_vs_pvpc.png")}</div>
  <h3>Gas</h3>
  <p>Pasar a la tarifa regulada (TUR.1) ahorraría unos {eur(med.loc[med.medida.str.contains('TUR'), 'ahorro_eur_anio'].iloc[0])} al año: el término fijo es algo más caro, pero el kWh cuesta la mitad.</p>
</section>

<section class="page">
  <p class="eyebrow">4 · Autoconsumo</p>
  <h2>Un kit de balcón se pagaría en unos {num(med.loc[med.medida.str.contains('balcón'), 'retorno_anios'].iloc[0], 1)} años</h2>
  <p>Producción de PVGIS (Comisión Europea) para la zona, cruzada hora a hora con el consumo real. La placa produce a mediodía, cuando el consumo de la vivienda es bajo en días laborables, así que solo se aprovecha en el momento el {bal['autoconsumo_pct']:.0f} % de lo que produce.</p>
  {img("04_solar_perfil.png")}
  {solar_html}
  <p class="nota">Supuestos: 800 € el kit de balcón y 2.700 € el tejado (orientativos); vida útil de 20 y 25 años; pérdida de rendimiento del 0,5 % al año; descuento del 3 %. En un piso de alquiler hace falta permiso del casero y de la comunidad, y hay que comunicar la instalación.</p>
  <h3>Cómo se ha hecho</h3>
  <ul>
    <li>Facturas en PDF leídas con Python. Cada una cuadra al céntimo con su total.</li>
    <li>Curva horaria de Datadis, contrastada con las facturas: diferencia del 0,6 %.</li>
    <li>Precios horarios oficiales de REE (PVPC y mercado OMIE) y producción solar de PVGIS.</li>
    <li>Precios regulados del gas (TUR.1) del BOE de 2026.</li>
  </ul>
  <p class="nota">Este informe no es una auditoría energética oficial (RD 56/2016) ni un certificado de eficiencia energética.</p>
</section>
</body></html>"""


def main():
    r = a.calcular()
    a.guardar(r)
    salida = RAIZ / "informe"
    sufijo = "" if os.environ.get("DIAG_DATOS", "real_local") == "real_local" else "_" + os.environ["DIAG_DATOS"]
    ruta_html = salida / f"informe_diagnostico{sufijo}.html"
    ruta_pdf = salida / f"informe_diagnostico{sufijo}.pdf"
    ruta_html.write_text(html(r), encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--allow-file-access-from-files", f"--print-to-pdf={ruta_pdf}", ruta_html.as_uri()],
                   check=True, capture_output=True)
    print("Informe:", ruta_pdf)


if __name__ == "__main__":
    main()
