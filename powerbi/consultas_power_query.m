// =============================================================================================
// Consultas de Power Query para el modelo "Diagnóstico energético"
// Cómo usarlas: ver powerbi/GUIA_POWERBI.md (paso 3). Cada bloque es una consulta distinta:
// en Power Query → Nueva consulta → Consulta en blanco → Editor avanzado → pegar el bloque
// (sin la línea "// ===== nombre =====") y renombrar la consulta con ese nombre.
// Los CSV usan coma como separador y punto decimal, por eso se tipan con la referencia "en-US".
// =============================================================================================

// ===== RutaDatos =====  (parámetro: cambia la ruta por la de tu carpeta, acabada en \)
"C:\Users\TU_USUARIO\Documents\diagnostico-energetico\powerbi_datos\" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ===== fnLeerCsv =====  (función auxiliar que usan todas las tablas)
(nombre as text, tipos as list) as table =>
let
    Origen = Csv.Document(File.Contents(RutaDatos & nombre & ".csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Cabeceras = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipado = Table.TransformColumnTypes(Cabeceras, tipos, "en-US")
in
    Tipado

// ===== dim_fecha =====
fnLeerCsv("dim_fecha", {{"fecha", type date}, {"anio", Int64.Type}, {"mes_num", Int64.Type}, {"mes", type text},
    {"dia_semana_num", Int64.Type}, {"dia_semana", type text}, {"tipo_dia", type text}, {"festivo", type logical}})

// ===== hechos_consumo_horario =====
fnLeerCsv("hechos_consumo_horario", {{"fecha", type date}, {"hora", Int64.Type}, {"kwh", type number}, {"periodo", type text},
    {"precio_pvpc_eur_kwh", type number}, {"precio_omie_eur_kwh", type number}, {"coste_pvpc_eur", type number}})

// ===== facturas_luz =====
fnLeerCsv("facturas_luz", {{"factura", type text}, {"inicio", type date}, {"fin", type date}, {"dias", Int64.Type},
    {"kwh_P1", type number}, {"kwh_P2", type number}, {"kwh_P3", type number}, {"kwh_total", type number},
    {"potencia_eur", Currency.Type}, {"energia_eur", Currency.Type}, {"peajes_cargos_eur", Currency.Type},
    {"contador_eur", Currency.Type}, {"impuesto_electrico_eur", Currency.Type}, {"iva_eur", Currency.Type},
    {"iva_pct", type number}, {"total_eur", Currency.Type}})

// ===== facturas_luz_conceptos =====
fnLeerCsv("facturas_luz_conceptos", {{"factura", type text}, {"fin", type date}, {"concepto", type text}, {"eur", Currency.Type}})

// ===== facturas_gas =====
fnLeerCsv("facturas_gas", {{"factura", type text}, {"inicio", type date}, {"fin", type date}, {"dias", Int64.Type},
    {"m3", type number}, {"kwh", type number}, {"fijo_eur", Currency.Type}, {"energia_eur", Currency.Type},
    {"cargos_puntuales_eur", Currency.Type}, {"iva_eur", Currency.Type}, {"total_eur", Currency.Type}})

// ===== potencias_max =====
fnLeerCsv("potencias_max", {{"fecha", type date}, {"hora", type text}, {"kw_max", type number}, {"periodo", type text},
    {"kw_contratada", type number}})

// ===== tarifas_escenarios =====
fnLeerCsv("tarifas_escenarios", {{"tarifa", type text}, {"eur_anio", Currency.Type}, {"ahorro_eur_anio", Currency.Type}})

// ===== indexada_vs_omie =====
fnLeerCsv("indexada_vs_omie", {{"factura", type text}, {"omie_eur_kwh", type number}, {"comercializadora_eur_kwh", type number},
    {"margen_eur_kwh", type number}})

// ===== gas_tur =====
fnLeerCsv("gas_tur", {{"factura", type text}, {"actual", Currency.Type}, {"tur", Currency.Type}})

// ===== solar_escenarios =====
fnLeerCsv("solar_escenarios", {{"escenario", type text}, {"instalacion", type text}, {"precio_luz", type text},
    {"produccion_kwh", type number}, {"autoconsumo_kwh", type number}, {"autoconsumo_pct", type number},
    {"cubre_consumo_pct", type number}, {"coste_eur", Currency.Type}, {"ahorro_eur_anio", Currency.Type},
    {"retorno_anios", type number}, {"van_eur", Currency.Type}, {"tir_pct", type number}})

// ===== solar_perfil_horario =====
fnLeerCsv("solar_perfil_horario", {{"hora", Int64.Type}, {"consumo_kwh", type number}, {"produccion_kwh", type number},
    {"autoconsumo_kwh", type number}, {"escenario", type text}})

// ===== medidas =====
fnLeerCsv("medidas", {{"medida", type text}, {"ahorro_eur_anio", Currency.Type}, {"inversion_eur", Currency.Type},
    {"nota", type text}, {"retorno_anios", type number}})

// ===== kpis =====
fnLeerCsv("kpis", {{"indicador", type text}, {"valor", type number}})
