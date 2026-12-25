# Diagnóstico energético de una vivienda con datos reales

Análisis completo del consumo de luz y gas de un piso de alquiler en la Comunidad de Madrid. Parte de las facturas en PDF y de la curva horaria de Datadis, y termina en un informe con medidas de ahorro ordenadas por plazo de retorno, un cuadro de mando en Streamlit y un modelo listo para Power BI.

Es el ejemplo completo del servicio **"Diagnóstico energético con datos"**: el mismo proceso y los mismos entregables que recibiría una empresa.

![Perfil de consumo](informe/figuras_sintetico/02_mapa_calor.png)

## Resultados del caso real

- **Unos 186 €/año de ahorro sin invertir nada**, sobre una factura de luz de unos 520 €/año y de gas de unos 160 €/año.
- **La tarifa indexada sigue al mercado al milímetro.** Su precio tiene una correlación de 0,98 con el OMIE, más unos 4,6 céntimos/kWh de margen. El precio de la energía se multiplicó por 5,5 en el año. Con los precios actuales, una tarifa fija de 0,14 €/kWh ahorraría unos 156 €/año, y compensa cualquier oferta por debajo de 0,21 €/kWh.
- **El 38 % de la luz se va en el consumo base:** 77 W constantes, unos 230 €/año. Cada 10 W menos son unos 30 €/año.
- **La potencia de 3,3 kW está bien ajustada.** El pico anual fue de 3,56 kW.
- **El gas en la TUR.1 ahorraría unos 18 €/año.**
- **Un kit solar de balcón de 800 W se recuperaría en unos 8–9 años.** Solo se aprovecha en el momento el 45 % de lo que produce, porque en días laborables el consumo es bajo a mediodía.

> Los datos reales no están en este repositorio. Los notebooks, el informe de ejemplo y el cuadro de mando se ejecutan con **datos sintéticos** que tienen la misma estructura, así que sus cifras no coinciden con las de arriba (ver *Datos y privacidad*).

## Galería

Gráficos generados con los datos sintéticos del repositorio.

| | |
|---|---|
| ![Tarifa indexada frente al mercado](informe/figuras_sintetico/03_indexada_vs_omie.png) | ![Evolución del precio de la luz](informe/figuras_sintetico/01_luz_precio.png) |
| La tarifa indexada frente al precio del mercado mayorista (OMIE) | Precio de la energía, peajes y coste total por kWh |
| ![Coste anual con cada tarifa](informe/figuras_sintetico/03_escenarios_luz.png) | ![Autoconsumo solar](informe/figuras_sintetico/04_solar_perfil.png) |
| Coste anual con cada tarifa | Producción solar frente al consumo de cada hora |

## Qué incluye

| Entregable | Dónde | Qué responde |
|---|---|---|
| Notebook 01 | `notebooks/01_factura_y_potencia.ipynb` | Cuánto pago y por qué, parte fija y variable, precio, impuestos y potencia |
| Notebook 02 | `notebooks/02_perfil_consumo.ipynb` | Cuándo consumo, consumo base y reparto por periodos |
| Notebook 03 | `notebooks/03_tarifas.ipynb` | Indexada frente al mercado, PVPC, tarifas fijas y TUR de gas |
| Notebook 04 | `notebooks/04_autoconsumo.ipynb` | Kit de balcón y tejado: autoconsumo, VAN, TIR y retorno |
| Informe PDF | `informe/informe_diagnostico_sintetico.pdf` | El entregable para el cliente, en 5 páginas |
| Cuadro de mando | `app/streamlit_app.py` | Interactivo: probar ofertas fijas, consumo base, escenarios solares |
| Power BI | `powerbi/` | Modelo en estrella, Power Query, DAX, tema y guía paso a paso |

## Cómo ejecutarlo

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
./ejecutar.sh sintetico                          # notebooks, informe PDF y CSV para Power BI
.venv/bin/streamlit run app/streamlit_app.py     # cuadro de mando
```

Con tus propios datos:
1. Coloca las facturas en PDF en `data/real_local/facturas_luz/` y `facturas_gas/`, y los CSV de Datadis en `data/real_local/datadis/`.
2. Ejecuta `./ejecutar.sh real`.

El extractor de facturas está hecho para el formato de una comercializadora concreta. Otro formato necesitaría ajustar las expresiones regulares de `src/extraer_facturas.py`.

Los precios horarios de REE se descargan con `src/precios_esios.py`, que necesita un token gratuito de ESIOS en la variable `ESIOS_API_TOKEN`. La producción solar sale de PVGIS con `src/pvgis.py`, sin token. Los dos resultados ya están en `data/precios/`.

## Cómo funciona

1. **Facturas:** `src/extraer_facturas.py` lee cada PDF con `pdfplumber` y expresiones regulares. Comprueba que la suma de conceptos más el IVA da el total; las 15 facturas cuadran al céntimo. No guarda titular, NIF, dirección, CUPS ni cuenta bancaria.
2. **Curva horaria:** 7.752 horas de Datadis, contrastadas con las facturas: diferencia del 0,6 % por periodo tarifario.
3. **Precios:** PVPC 2.0TD (indicador 1001) y mercado diario OMIE (indicador 600) de REE ESIOS, hora a hora.
4. **Gas:** precios de la TUR.1 de 2026 publicados en el BOE.
5. **Solar:** producción horaria de un año tipo de PVGIS (Comisión Europea), cruzada con el consumo de cada hora.
6. **Cálculos compartidos:** `src/analisis.py` reúne todo lo anterior para que el informe, Streamlit y Power BI den las mismas cifras. Las medidas que ahorran kWh se valoran con el precio de la tarifa recomendada, para no contar dos veces el ahorro.

## Estructura

```
├── app/streamlit_app.py      cuadro de mando
├── data/
│   ├── precios/              REE (PVPC, OMIE) y PVGIS: datos públicos
│   ├── sintetico/            datos de ejemplo
│   └── real_local/           datos reales (excluidos de Git)
├── informe/                  informe PDF y gráficos (solo la versión sintética se publica)
├── notebooks/                crear_0X.py genera cada notebook; ./ejecutar.sh los ejecuta
├── powerbi/                  guía, Power Query, DAX y tema
├── src/
│   ├── extraer_facturas.py   PDF → CSV
│   ├── precios_esios.py      precios horarios de REE
│   ├── pvgis.py              producción solar
│   ├── analisis.py           cálculos compartidos
│   ├── informe.py            informe PDF
│   ├── exportar_powerbi.py   tablas para Power BI
│   └── generar_sintetico.py  datos de ejemplo
└── ejecutar.sh
```

## Datos y privacidad

- Las facturas, la curva de Datadis y todo lo que se genera con ellas están en `data/real_local/` y en carpetas excluidas de Git.
- Los datos sintéticos parten de los reales con estos cambios:
  - Días barajados dentro de cada mes, sin mezclar laborables con fines de semana.
  - Un factor de escala y ruido aleatorio en cada hora: la correlación hora a hora con la curva real es de 0,29.
  - Facturas recalculadas con esa curva.
  - CUPS e identificadores ficticios.

## Limitaciones

- La curva cubre unos 11 meses. Los importes anuales se extrapolan y faltan los meses de invierno del gas.
- Las tarifas fijas del informe son ejemplos de precio, no ofertas reales. Antes de cambiar, hay que compararlas en el [comparador de la CNMC](https://comparador.cnmc.gob.es).
- El precio de la TUR del 2T de 2026 sale de prensa. El margen del PVPC (3,113 €/kW·año) es un supuesto.
- Los costes de las placas son orientativos.
- No es una auditoría energética oficial (RD 56/2016) ni un certificado de eficiencia energética.

## Autor

Carlos Martín López · Data Scientist · Energía, industria y Power BI
