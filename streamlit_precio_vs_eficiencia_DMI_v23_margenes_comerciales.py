# streamlit_precio_vs_eficiencia_DMI.py
# Ejecutar:
#   streamlit run streamlit_precio_vs_eficiencia_DMI.py --server.address localhost --server.port 8520

from io import BytesIO
from datetime import datetime
from pathlib import Path
import re
import pandas as pd
import numpy as np
import streamlit as st

st.set_page_config(
    page_title="Precio vs Eficiencia DMI",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Plantilla inteligente: Precio vs Eficiencia por tipo de mezcla")
st.caption("Compara cualquier mes base contra otro mes real o contra una simulación manual futura.")

# -----------------------------
# Datos base según informes adjuntos
# -----------------------------
DEFAULT_PARAMETROS = pd.DataFrame([
    {"variable": "Toneladas", "febrero_base": 1734.42, "abril_actual": 2571.19, "manual": 2571.19, "unidad": "ton"},
    {"variable": "AC30 kg/ton", "febrero_base": 51.65, "abril_actual": 50.67, "manual": 50.67, "unidad": "kg/ton"},
    {"variable": "Diésel gl/ton", "febrero_base": 3.43, "abril_actual": 1.95, "manual": 1.95, "unidad": "gal/ton"},
    {"variable": "Precio AC30", "febrero_base": 0.6624, "abril_actual": 0.7703, "manual": 0.7703, "unidad": "USD/kg"},
    {"variable": "Precio Diésel", "febrero_base": 2.7955, "abril_actual": 4.5449, "manual": 4.5449, "unidad": "USD/gal"},
    {"variable": "Margen conservador", "febrero_base": 0.00, "abril_actual": 1.00, "manual": 1.00, "unidad": "USD/ton"},
    {"variable": "Margen defensivo", "febrero_base": 0.00, "abril_actual": 2.00, "manual": 2.00, "unidad": "USD/ton"},
])

DEFAULT_PROVEEDORES_AC30 = pd.DataFrame([
    {"proveedor": "Vital/Puma AC30", "precio_usd_kg": 0.8900, "densidad": 3.861},
    {"proveedor": "Chevron", "precio_usd_kg": 0.8472, "densidad": 3.862},
    {"proveedor": "BITUTRADE", "precio_usd_kg": 0.8362, "densidad": 3.908},
])

# Meses cargados desde informes mensuales disponibles.
# Puedes agregar nuevos meses copiando una línea y cambiando los valores.
DEFAULT_MESES_DISPONIBLES = pd.DataFrame([
    {
        "mes": "Febrero 2026",
        "toneladas": 1734.42,
        "ac30_kg_ton": 51.65,
        "diesel_gl_ton": 3.43,
        "precio_ac30_usd_kg": 0.6624,
        "precio_diesel_usd_gal": 2.7955,
    },
    {
        "mes": "Abril 2026",
        "toneladas": 2571.19,
        "ac30_kg_ton": 50.67,
        "diesel_gl_ton": 1.95,
        "precio_ac30_usd_kg": 0.7703,
        "precio_diesel_usd_gal": 4.5449,
    },
    {
        "mes": "Mes siguiente / Manual",
        "toneladas": 2571.19,
        "ac30_kg_ton": 50.67,
        "diesel_gl_ton": 1.95,
        "precio_ac30_usd_kg": 0.8362,
        "precio_diesel_usd_gal": 4.5416,
    },
])

DEFAULT_MATERIALES = pd.DataFrame([
    {"material": "Polvillo Argos", "precio_base_usd_ton": 10.1650, "precio_actual_usd_ton": 10.7000},
    {"material": "Piedra #7 Argos", "precio_base_usd_ton": 13.6425, "precio_actual_usd_ton": 14.1775},
    {"material": "Arena", "precio_base_usd_ton": 9.1119, "precio_actual_usd_ton": 10.6276},
    {"material": "Polvo Meco", "precio_base_usd_ton": 12.3539, "precio_actual_usd_ton": 12.8001},
    {"material": "P #7 Argos", "precio_base_usd_ton": 13.6425, "precio_actual_usd_ton": 14.1775},
    {"material": "P #67 Argos", "precio_base_usd_ton": 13.6425, "precio_actual_usd_ton": 14.1775},
    {"material": "POLVILLO P2 MECO", "precio_base_usd_ton": 12.3539, "precio_actual_usd_ton": 12.8001},
])

DEFAULT_RECETAS = pd.DataFrame([
    # Última receta IVB detectada en reportes ejecutivos recientes
    {"tipo_mezcla": "IVB", "material": "Polvillo Argos", "porcentaje": 50.0},
    {"tipo_mezcla": "IVB", "material": "Piedra #7 Argos", "porcentaje": 37.0},
    {"tipo_mezcla": "IVB", "material": "Arena", "porcentaje": 13.0},

    # Última receta MS22 detectada en reportes ejecutivos recientes
    {"tipo_mezcla": "MS22", "material": "Polvo Meco", "porcentaje": 49.0},
    {"tipo_mezcla": "MS22", "material": "P #7 Argos", "porcentaje": 21.0},
    {"tipo_mezcla": "MS22", "material": "P #67 Argos", "porcentaje": 30.0},

    # MODIFICADO se mantiene igual porque no hay producción reciente
    {"tipo_mezcla": "MODIFICADO", "material": "POLVILLO P2 MECO", "porcentaje": 53.0},
    {"tipo_mezcla": "MODIFICADO", "material": "P #7 Argos", "porcentaje": 38.0},
    {"tipo_mezcla": "MODIFICADO", "material": "Arena", "porcentaje": 9.0},
])

def get_param(df: pd.DataFrame, variable: str, columna: str) -> float:
    row = df.loc[df["variable"] == variable]
    if row.empty:
        return 0.0
    return float(row.iloc[0][columna])

def aplicar_mes_a_parametros(parametros: pd.DataFrame, meses_df: pd.DataFrame, mes: str) -> pd.DataFrame:
    """Copia los valores del mes seleccionado hacia la columna manual."""
    df = parametros.copy()
    fila = meses_df.loc[meses_df["mes"] == mes]
    if fila.empty:
        return df
    fila = fila.iloc[0]

    mapa = {
        "Toneladas": "toneladas",
        "AC30 kg/ton": "ac30_kg_ton",
        "Diésel gl/ton": "diesel_gl_ton",
        "Precio AC30": "precio_ac30_usd_kg",
        "Precio Diésel": "precio_diesel_usd_gal",
    }

    for variable, campo in mapa.items():
        df.loc[df["variable"] == variable, "manual"] = float(fila[campo])

    return df

def leer_texto_pdf(pdf_path: Path) -> str:
    """
    Lee texto de un PDF usando varias librerías posibles.
    Recomendado instalar:
        pip install pypdf
    """
    errores = []

    # Opción 1: pypdf
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        texto = "\n".join((page.extract_text() or "") for page in reader.pages)
        if texto.strip():
            return texto
    except Exception as e:
        errores.append(f"pypdf: {e}")

    # Opción 2: PyPDF2
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(str(pdf_path))
        texto = "\n".join((page.extract_text() or "") for page in reader.pages)
        if texto.strip():
            return texto
    except Exception as e:
        errores.append(f"PyPDF2: {e}")

    # Opción 3: PyMuPDF
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        texto = "\n".join(page.get_text() for page in doc)
        if texto.strip():
            return texto
    except Exception as e:
        errores.append(f"PyMuPDF: {e}")

    # Opción 4: pdfplumber
    try:
        import pdfplumber
        with pdfplumber.open(str(pdf_path)) as pdf:
            texto = "\n".join((page.extract_text() or "") for page in pdf.pages)
        if texto.strip():
            return texto
    except Exception as e:
        errores.append(f"pdfplumber: {e}")

    st.session_state["ultimo_error_pdf"] = " | ".join(errores)
    return ""

def numero_desde_texto(valor: str) -> float:
    """Convierte valores tipo '2,571.19' o '$99,602.94' a float."""
    if valor is None:
        return 0.0
    limpio = str(valor).replace("$", "").replace(",", "").replace("gal", "").replace("kg", "").strip()
    try:
        return float(limpio)
    except Exception:
        return 0.0

def extraer_mes_desde_pdf(pdf_path: Path, precio_ac30_default: float = 0.8362, precio_diesel_default: float = 4.5416) -> dict | None:
    """
    Extrae resumen mensual de un informe PDF DMI.
    Busca: Total Toneladas, AC30 kg/ton, Diésel gl/ton, costos y consumos para inferir precios.
    """
    texto = leer_texto_pdf(pdf_path)
    if not texto.strip():
        return None

    # Fecha del nombre: informe_mensual_consumo_prod_DMI_2026-05-05.pdf
    nombre = pdf_path.name
    fecha_match = re.search(r"(20\d{2})[-_](\d{2})[-_](\d{2})", nombre)
    if fecha_match:
        year, month, _day = fecha_match.groups()
        meses_es = {
            "01": "Enero", "02": "Febrero", "03": "Marzo", "04": "Abril",
            "05": "Mayo", "06": "Junio", "07": "Julio", "08": "Agosto",
            "09": "Septiembre", "10": "Octubre", "11": "Noviembre", "12": "Diciembre"
        }
        mes_nombre = f"{meses_es.get(month, month)} {year}"
    else:
        mes_nombre = pdf_path.stem

    def buscar(patron: str) -> float:
        m = re.search(patron, texto, flags=re.IGNORECASE)
        return numero_desde_texto(m.group(1)) if m else 0.0

    toneladas = buscar(r"Total\s+Toneladas:\s*([\d,]+\.?\d*)")
    ac30_kg_ton = buscar(r"AC30\s*\(kg/ton\):\s*([\d,]+\.?\d*)")
    diesel_gl_ton = buscar(r"Di[ée]sel\s*\(gl/ton\):\s*([\d,]+\.?\d*)")

    masa_ac30 = buscar(r"Masa\s+AC30\s+Usada:\s*([\d,]+\.?\d*)")
    combustible = buscar(r"Combustible\s+Usado:\s*([\d,]+\.?\d*)")
    costo_ac30 = buscar(r"Costo\s+AC30:\s*\$?\s*([\d,]+\.?\d*)")
    costo_diesel = buscar(r"Costo\s+Diesel:\s*\$?\s*([\d,]+\.?\d*)")

    precio_ac30 = (costo_ac30 / masa_ac30) if masa_ac30 > 0 and costo_ac30 > 0 else precio_ac30_default
    precio_diesel = (costo_diesel / combustible) if combustible > 0 and costo_diesel > 0 else precio_diesel_default

    if toneladas <= 0 and ac30_kg_ton <= 0 and diesel_gl_ton <= 0:
        return None

    return {
        "mes": mes_nombre,
        "toneladas": round(toneladas, 2),
        "ac30_kg_ton": round(ac30_kg_ton, 4),
        "diesel_gl_ton": round(diesel_gl_ton, 4),

        # Precios calculados directamente del informe:
        # Precio AC30 = Costo AC30 / Masa AC30 Usada
        # Precio Diésel = Costo Diesel / Combustible Usado
        "precio_ac30_usd_kg": round(precio_ac30, 4),
        "precio_diesel_usd_gal": round(precio_diesel, 4),

        # Trazabilidad para validar de dónde salen los precios
        "costo_ac30_total": round(costo_ac30, 2),
        "masa_ac30_usada_kg": round(masa_ac30, 2),
        "costo_diesel_total": round(costo_diesel, 2),
        "combustible_usado_gal": round(combustible, 2),
    }

def escanear_pdfs_mensuales(carpeta: str, precio_ac30_default: float, precio_diesel_default: float) -> pd.DataFrame:
    """Escanea la carpeta del .py y subcarpetas cercanas para extraer meses desde PDFs."""
    base = Path(carpeta).expanduser().resolve()
    if not base.exists() or not base.is_dir():
        return pd.DataFrame()

    registros = []

    # Busca en la carpeta y subcarpetas. Esto permite que el PDF esté al lado del .py
    # o dentro de una carpeta hija como informes/, pdf/, reportes/, etc.
    pdfs = sorted(base.rglob("*.pdf"))

    for pdf in pdfs:
        dato = extraer_mes_desde_pdf(pdf, precio_ac30_default, precio_diesel_default)
        if dato:
            dato["archivo_pdf"] = str(pdf)
            registros.append(dato)

    if not registros:
        return pd.DataFrame()

    df = pd.DataFrame(registros)
    # Evitar duplicados por mes. Si hay varios PDFs del mismo mes, deja el último por orden de archivo.
    df = df.drop_duplicates(subset=["mes"], keep="last")
    return df


def extraer_receta_desde_xlsx(xlsx_path: Path) -> pd.DataFrame:
    """
    Extrae la receta desde la hoja 'Agregados' de un resumen ejecutivo DMI.
    Espera columnas: Mezcla, Material, %, Ton material, Precio, Costo.
    """
    try:
        df = pd.read_excel(xlsx_path, sheet_name="Agregados")
    except Exception:
        return pd.DataFrame(columns=["tipo_mezcla", "material", "porcentaje"])

    if df.empty:
        return pd.DataFrame(columns=["tipo_mezcla", "material", "porcentaje"])

    columnas = {str(c).strip().lower(): c for c in df.columns}
    col_mezcla = columnas.get("mezcla")
    col_material = columnas.get("material")
    col_pct = columnas.get("%")

    if not col_mezcla or not col_material or not col_pct:
        return pd.DataFrame(columns=["tipo_mezcla", "material", "porcentaje"])

    receta = df[[col_mezcla, col_material, col_pct]].copy()
    receta.columns = ["tipo_mezcla", "material", "porcentaje"]
    receta = receta.dropna(subset=["tipo_mezcla", "material", "porcentaje"])
    receta["tipo_mezcla"] = receta["tipo_mezcla"].astype(str).str.strip()
    receta["material"] = receta["material"].astype(str).str.strip()
    receta["porcentaje"] = pd.to_numeric(receta["porcentaje"], errors="coerce")
    receta = receta.dropna(subset=["porcentaje"])

    return receta


def aplicar_receta_detectada(recetas_actuales: pd.DataFrame, receta_nueva: pd.DataFrame) -> pd.DataFrame:
    """
    Actualiza solo las mezclas presentes en el Excel.
    Si el Excel trae IVB, reemplaza IVB.
    Si trae MS22, reemplaza MS22.
    Si no trae MODIFICADO, MODIFICADO queda igual.
    """
    if receta_nueva.empty:
        return recetas_actuales.copy()

    mezclas_actualizar = receta_nueva["tipo_mezcla"].dropna().unique().tolist()

    recetas_filtradas = recetas_actuales[
        ~recetas_actuales["tipo_mezcla"].isin(mezclas_actualizar)
    ].copy()

    combinado = pd.concat([recetas_filtradas, receta_nueva], ignore_index=True)

    orden_mezclas = {"IVB": 1, "MS22": 2, "MODIFICADO": 3}
    combinado["_orden"] = combinado["tipo_mezcla"].map(orden_mezclas).fillna(99)
    combinado = combinado.sort_values(["_orden", "tipo_mezcla", "material"]).drop(columns=["_orden"])

    return combinado.reset_index(drop=True)


def calcular_analisis(parametros: pd.DataFrame, materiales: pd.DataFrame, recetas: pd.DataFrame, precio_venta_df: pd.DataFrame, tomar_eficiencia: bool = True) -> pd.DataFrame:
    mat = materiales.copy()
    rec = recetas.copy()
    precios = precio_venta_df.copy()

    rec = rec.merge(mat, on="material", how="left")
    rec["costo_base_agregado"] = rec["porcentaje"] / 100 * rec["precio_base_usd_ton"]
    rec["costo_actual_agregado"] = rec["porcentaje"] / 100 * rec["precio_actual_usd_ton"]

    ag = rec.groupby("tipo_mezcla", as_index=False).agg(
        agregados_base=("costo_base_agregado", "sum"),
        agregados_actual=("costo_actual_agregado", "sum")
    )
    ag["impacto_agregados"] = ag["agregados_actual"] - ag["agregados_base"]

    ac30_kg_base = get_param(parametros, "AC30 kg/ton", "febrero_base")
    diesel_gl_base = get_param(parametros, "Diésel gl/ton", "febrero_base")

    # Modo de simulación:
    # - True: compara precio + eficiencia real/manual.
    # - False: congela la eficiencia de febrero y mide solo impacto por precio.
    if tomar_eficiencia:
        ac30_kg_actual = get_param(parametros, "AC30 kg/ton", "manual")
        diesel_gl_actual = get_param(parametros, "Diésel gl/ton", "manual")
    else:
        ac30_kg_actual = ac30_kg_base
        diesel_gl_actual = diesel_gl_base

    ac30_precio_base = get_param(parametros, "Precio AC30", "febrero_base")
    ac30_precio_actual = get_param(parametros, "Precio AC30", "manual")
    diesel_precio_base = get_param(parametros, "Precio Diésel", "febrero_base")
    diesel_precio_actual = get_param(parametros, "Precio Diésel", "manual")
    margen_conservador = get_param(parametros, "Margen conservador", "manual")
    margen_defensivo = get_param(parametros, "Margen defensivo", "manual")

    ag["costo_ac30_base_usd_ton"] = ac30_kg_base * ac30_precio_base
    ag["costo_ac30_actual_usd_ton"] = ac30_kg_actual * ac30_precio_actual
    ag["costo_diesel_base_usd_ton"] = diesel_gl_base * diesel_precio_base
    ag["costo_diesel_actual_usd_ton"] = diesel_gl_actual * diesel_precio_actual

    ag["impacto_ac30"] = ag["costo_ac30_actual_usd_ton"] - ag["costo_ac30_base_usd_ton"]
    ag["impacto_diesel"] = ag["costo_diesel_actual_usd_ton"] - ag["costo_diesel_base_usd_ton"]
    ag["aumento_minimo_usd_ton"] = ag["impacto_ac30"] + ag["impacto_diesel"] + ag["impacto_agregados"]
    ag["aumento_conservador_usd_ton"] = ag["aumento_minimo_usd_ton"] + margen_conservador
    ag["aumento_defensivo_usd_ton"] = ag["aumento_minimo_usd_ton"] + margen_defensivo

    ag = ag.merge(precios, on="tipo_mezcla", how="left")
    ag["precio_venta_actual"] = ag["precio_venta_actual"].fillna(0)
    ag["precio_recomendado_minimo"] = ag["precio_venta_actual"] + ag["aumento_minimo_usd_ton"]
    ag["precio_recomendado_conservador"] = ag["precio_venta_actual"] + ag["aumento_conservador_usd_ton"]
    ag["precio_recomendado_defensivo"] = ag["precio_venta_actual"] + ag["aumento_defensivo_usd_ton"]
    ag["decision"] = ag["aumento_minimo_usd_ton"].apply(lambda x: "SUBIR" if x > 0 else ("BAJAR" if x < 0 else "SIN CAMBIO"))
    return ag.sort_values("tipo_mezcla")

def to_excel_bytes(parametros, materiales, recetas, proveedores_ac30, meses_disponibles, analisis):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        parametros.to_excel(writer, sheet_name="Parametros", index=False)
        materiales.to_excel(writer, sheet_name="Materiales", index=False)
        recetas.to_excel(writer, sheet_name="Recetas_Mezclas", index=False)
        proveedores_ac30.to_excel(writer, sheet_name="Proveedores_AC30", index=False)
        meses_disponibles.to_excel(writer, sheet_name="Meses_Disponibles", index=False)
        analisis.to_excel(writer, sheet_name="Analisis_Por_Mezcla", index=False)
    output.seek(0)
    return output.getvalue()

# -----------------------------
# Sidebar
# -----------------------------
st.sidebar.header("⚙️ Control del análisis")
st.sidebar.info("Selecciona un mes cargado o usa modo manual. Para agregar un PDF, selecciónalo y presiona Aplicar PDF seleccionado.")

modo_analisis = st.sidebar.radio(
    "Modo de análisis:",
    ["Comparación real entre meses", "Simulación manual futura"],
    index=0,
    help=(
        "Comparación real: usa datos reales del mes base y mes comparación. "
        "Simulación manual: usa un mes base y permite modificar precios/eficiencia manualmente."
    )
)

# Session state
if "parametros" not in st.session_state:
    st.session_state.parametros = DEFAULT_PARAMETROS.copy()
if "meses_disponibles" not in st.session_state:
    st.session_state.meses_disponibles = DEFAULT_MESES_DISPONIBLES.copy()
if "auto_pdf_scan_done" not in st.session_state:
    st.session_state.auto_pdf_scan_done = False
if "mes_comparacion_actual" not in st.session_state:
    st.session_state.mes_comparacion_actual = "Mes siguiente / Manual"
if "pending_mes_comparacion" not in st.session_state:
    st.session_state.pending_mes_comparacion = None
if "materiales" not in st.session_state:
    st.session_state.materiales = DEFAULT_MATERIALES.copy()
if "recetas" not in st.session_state:
    st.session_state.recetas = DEFAULT_RECETAS.copy()
if "proveedores_ac30" not in st.session_state:
    st.session_state.proveedores_ac30 = DEFAULT_PROVEEDORES_AC30.copy()
if "precios_venta" not in st.session_state:
    st.session_state.precios_venta = pd.DataFrame({
        "tipo_mezcla": ["IVB", "MS22", "MODIFICADO"],
        "precio_venta_actual": [72.00, 78.00, 89.00],
    })

# Selector de meses disponibles para comparación.
meses_lista = st.session_state.meses_disponibles["mes"].tolist()
meses_reales_lista = [m for m in meses_lista if m != "Mes siguiente / Manual"]

if "mes_base_actual" not in st.session_state:
    st.session_state.mes_base_actual = "Febrero 2026" if "Febrero 2026" in meses_lista else meses_reales_lista[0]

if "mes_comparacion_actual" not in st.session_state:
    st.session_state.mes_comparacion_actual = "Abril 2026" if "Abril 2026" in meses_lista else (meses_reales_lista[-1] if meses_reales_lista else meses_lista[-1])

# Mantener selección aunque se carguen nuevos PDFs.
if st.session_state.pending_mes_comparacion is not None:
    st.session_state.mes_comparacion_actual = st.session_state.pending_mes_comparacion
    st.session_state.pending_mes_comparacion = None

if st.session_state.mes_base_actual not in meses_reales_lista:
    st.session_state.mes_base_actual = meses_reales_lista[0] if meses_reales_lista else meses_lista[0]

if modo_analisis == "Comparación real entre meses":
    opciones_comparacion = meses_reales_lista
    if st.session_state.mes_comparacion_actual not in opciones_comparacion:
        st.session_state.mes_comparacion_actual = opciones_comparacion[-1]
else:
    opciones_comparacion = ["Mes siguiente / Manual"]
    st.session_state.mes_comparacion_actual = "Mes siguiente / Manual"

mes_base = st.sidebar.selectbox(
    "Mes base:",
    meses_reales_lista,
    index=meses_reales_lista.index(st.session_state.mes_base_actual) if st.session_state.mes_base_actual in meses_reales_lista else 0,
    key="selector_mes_base",
    help="Este mes será la referencia base para calcular aumentos o bajas."
)
st.session_state.mes_base_actual = mes_base

if modo_analisis == "Comparación real entre meses":
    mes_comparacion = st.sidebar.selectbox(
        "Comparar contra:",
        opciones_comparacion,
        index=opciones_comparacion.index(st.session_state.mes_comparacion_actual) if st.session_state.mes_comparacion_actual in opciones_comparacion else 0,
        key="selector_mes_comparacion_real",
        help="Este mes real será comparado contra el mes base."
    )
else:
    mes_comparacion = "Mes siguiente / Manual"
    st.sidebar.caption("Comparar contra: **Escenario manual futuro**")

st.session_state.mes_comparacion_actual = mes_comparacion

# Aplicar mes base a columna febrero_base.
base_temp = aplicar_mes_a_parametros(
    st.session_state.parametros,
    st.session_state.meses_disponibles,
    mes_base
)

for var in ["Toneladas", "AC30 kg/ton", "Diésel gl/ton", "Precio AC30", "Precio Diésel"]:
    valor_base = base_temp.loc[
        base_temp["variable"] == var, "manual"
    ].iloc[0]
    st.session_state.parametros.loc[
        st.session_state.parametros["variable"] == var, "febrero_base"
    ] = valor_base

# Aplicar mes de comparación real a columna manual.
# En simulación manual, la columna manual queda editable y se modifica desde el simulador.
if modo_analisis == "Comparación real entre meses":
    st.session_state.parametros = aplicar_mes_a_parametros(
        st.session_state.parametros,
        st.session_state.meses_disponibles,
        mes_comparacion
    )

st.sidebar.divider()
st.sidebar.subheader("📁 PDFs disponibles")

# Detecta automáticamente PDFs en la misma carpeta del ejecutable/script.
# Para evitar que la app se quede recargando, el PDF solo se procesa al presionar el botón.
carpeta_script = Path.cwd()
pdfs_disponibles = sorted(carpeta_script.glob("*.pdf"))

if pdfs_disponibles:
    nombres_pdf = [pdf.name for pdf in pdfs_disponibles]

    pdf_seleccionado = st.sidebar.selectbox(
        "Selecciona un informe mensual",
        ["-- Seleccionar PDF --"] + nombres_pdf,
        key="pdf_seleccionado_sidebar"
    )

    if st.sidebar.button("Aplicar PDF seleccionado", disabled=(pdf_seleccionado == "-- Seleccionar PDF --")):
        pdf_path = carpeta_script / pdf_seleccionado

        dato_pdf = extraer_mes_desde_pdf(
            pdf_path,
            float(get_param(st.session_state.parametros, "Precio AC30", "manual")),
            float(get_param(st.session_state.parametros, "Precio Diésel", "manual")),
        )

        if dato_pdf:
            nuevo = pd.DataFrame([dato_pdf])
            st.session_state.meses_disponibles = pd.concat(
                [st.session_state.meses_disponibles, nuevo],
                ignore_index=True
            ).drop_duplicates(subset=["mes"], keep="last").reset_index(drop=True)

            st.session_state.pending_mes_comparacion = dato_pdf["mes"]
            st.session_state.parametros = aplicar_mes_a_parametros(
                st.session_state.parametros,
                st.session_state.meses_disponibles,
                dato_pdf["mes"]
            )

            st.sidebar.success(f"Mes cargado y aplicado: {dato_pdf['mes']}")
            st.sidebar.caption(
                f"Toneladas: {dato_pdf['toneladas']:,.2f} | "
                f"AC30 kg/ton: {dato_pdf['ac30_kg_ton']:.2f} | "
                f"Diésel gl/ton: {dato_pdf['diesel_gl_ton']:.2f} | "
                f"Precio AC30: ${dato_pdf['precio_ac30_usd_kg']:.4f}/kg | "
                f"Precio Diésel: ${dato_pdf['precio_diesel_usd_gal']:.4f}/gal"
            )
            st.rerun()
        else:
            st.sidebar.warning("No pude leer correctamente ese PDF.")
            st.sidebar.info("Instala en la terminal: pip install pypdf")
            if "ultimo_error_pdf" in st.session_state:
                st.sidebar.caption(st.session_state["ultimo_error_pdf"])
else:
    st.sidebar.warning(
        "No encontré PDFs en la carpeta del Streamlit. "
        "Coloca los informes mensuales PDF junto al archivo .py."
    )

st.sidebar.divider()
st.sidebar.subheader("🧪 Recetas desde Excel")

xlsx_disponibles = sorted(carpeta_script.glob("*.xlsx"))

if xlsx_disponibles:
    nombres_xlsx = [x.name for x in xlsx_disponibles]
    xlsx_seleccionado = st.sidebar.selectbox(
        "Selecciona resumen ejecutivo",
        ["-- Seleccionar Excel --"] + nombres_xlsx,
        key="xlsx_receta_seleccionado"
    )

    if st.sidebar.button("Aplicar receta del Excel", disabled=(xlsx_seleccionado == "-- Seleccionar Excel --")):
        receta_excel = extraer_receta_desde_xlsx(carpeta_script / xlsx_seleccionado)

        if receta_excel.empty:
            st.sidebar.warning("No pude leer la hoja Agregados o la receta del Excel.")
        else:
            st.session_state.recetas = aplicar_receta_detectada(
                st.session_state.recetas,
                receta_excel
            )

            mezclas = ", ".join(receta_excel["tipo_mezcla"].unique().tolist())
            st.sidebar.success(f"Receta actualizada para: {mezclas}")
else:
    st.sidebar.caption("No encontré archivos Excel junto al .py.")

st.sidebar.divider()
st.sidebar.subheader("🔎 Modo de comparación")
modo_eficiencia = st.sidebar.radio(
    "Impacto de precios:",
    [
        "Precio + eficiencia real/manual",
        "Solo precio (sin tomar eficiencia)"
    ],
    index=0,
    help=(
        "Con eficiencia: usa los consumos gl/ton y kg/ton actuales/manuales. "
        "Solo precio: mantiene los consumos de febrero y calcula únicamente el efecto del cambio de precio."
    )
)
tomar_eficiencia = modo_eficiencia == "Precio + eficiencia real/manual"

# -----------------------------
# Inputs editables
# -----------------------------
tab1, tab2, tab3, tab4 = st.tabs(["📌 Parámetros", "🧱 Materiales", "🧪 Recetas", "💰 Precios y márgenes"])

with tab1:
    if modo_analisis == "Simulación manual futura":
        st.subheader("Simulador rápido de AC30 y Diésel")

        proveedores = st.session_state.proveedores_ac30.copy()
        proveedor_default = "BITUTRADE" if "BITUTRADE" in proveedores["proveedor"].tolist() else proveedores.iloc[0]["proveedor"]

        colp1, colp2, colp3 = st.columns(3)
        with colp1:
            proveedor_ac30 = st.selectbox(
                "Proveedor AC30",
                proveedores["proveedor"].tolist(),
                index=proveedores["proveedor"].tolist().index(proveedor_default)
            )

        fila_proveedor = proveedores.loc[proveedores["proveedor"] == proveedor_ac30].iloc[0]
        with colp2:
            precio_ac30_manual = st.number_input(
                "Precio AC30 simulado (USD/kg)",
                min_value=0.0000,
                value=float(fila_proveedor["precio_usd_kg"]),
                step=0.0001,
                format="%.4f",
                key=f"precio_ac30_manual_futuro_{proveedor_ac30}"
            )
        with colp3:
            precio_diesel_manual = st.number_input(
                "Precio Diésel simulado (USD/gal)",
                min_value=0.0000,
                value=float(get_param(st.session_state.parametros, "Precio Diésel", "manual")),
                step=0.0001,
                format="%.4f"
            )

        st.caption(
            f"Densidad AC30 seleccionada: **{float(fila_proveedor['densidad']):.3f}** | "
            "El cálculo usa el precio en USD/kg. La densidad queda visible como referencia operativa."
        )

        st.session_state.parametros.loc[
            st.session_state.parametros["variable"] == "Precio AC30", "manual"
        ] = precio_ac30_manual
        st.session_state.parametros.loc[
            st.session_state.parametros["variable"] == "Precio Diésel", "manual"
        ] = precio_diesel_manual
    else:
        st.info(
            "Modo comparación real: estás comparando meses reales. "
            "Abajo puedes activar un ajuste manual opcional para simular cambios de AC30 o diésel sobre el mes comparado."
        )

        usar_ajuste_manual_real = st.checkbox(
            "Activar ajuste manual sobre el mes comparado",
            value=False,
            help="Permite modificar AC30 y diésel sin cambiar el mes base. Útil para comparar un mes real y luego simular un precio nuevo."
        )

        if usar_ajuste_manual_real:
            proveedores = st.session_state.proveedores_ac30.copy()
            proveedor_default = "BITUTRADE" if "BITUTRADE" in proveedores["proveedor"].tolist() else proveedores.iloc[0]["proveedor"]

            colp1, colp2, colp3 = st.columns(3)
            with colp1:
                proveedor_ac30 = st.selectbox(
                    "Proveedor AC30 para simulación",
                    proveedores["proveedor"].tolist(),
                    index=proveedores["proveedor"].tolist().index(proveedor_default),
                    key="proveedor_ac30_real"
                )

            fila_proveedor = proveedores.loc[proveedores["proveedor"] == proveedor_ac30].iloc[0]
            with colp2:
                precio_ac30_manual_real = st.number_input(
                    "Precio AC30 simulado (USD/kg)",
                    min_value=0.0000,
                    value=float(fila_proveedor["precio_usd_kg"]),
                    step=0.0001,
                    format="%.4f",
                    key=f"precio_ac30_manual_real_{proveedor_ac30}"
                )
            with colp3:
                precio_diesel_manual_real = st.number_input(
                    "Precio Diésel simulado (USD/gal)",
                    min_value=0.0000,
                    value=float(get_param(st.session_state.parametros, "Precio Diésel", "manual")),
                    step=0.0001,
                    format="%.4f",
                    key="precio_diesel_manual_real"
                )

            st.caption(
                f"Densidad AC30 seleccionada: **{float(fila_proveedor['densidad']):.3f}** | "
                "Este ajuste solo cambia los precios simulados; conserva los consumos del mes comparado."
            )

            st.session_state.parametros.loc[
                st.session_state.parametros["variable"] == "Precio AC30", "manual"
            ] = precio_ac30_manual_real
            st.session_state.parametros.loc[
                st.session_state.parametros["variable"] == "Precio Diésel", "manual"
            ] = precio_diesel_manual_real

    st.subheader("Parámetros base vs comparación")
    st.info("Puedes editar AC30 kg/ton, Diésel gl/ton, márgenes y también los precios manuales. Si cambias proveedor, el precio AC30 se actualiza arriba.")
    st.session_state.parametros = st.data_editor(
        st.session_state.parametros,
        use_container_width=True,
        num_rows="fixed",
        column_config={
            "febrero_base": st.column_config.NumberColumn(f"Base: {mes_base}", format="%.4f"),
            "abril_actual": st.column_config.NumberColumn("Referencia Abril", format="%.4f"),
            "manual": st.column_config.NumberColumn(
                f"Comparación: {mes_comparacion}" if modo_analisis == "Comparación real entre meses" else "Escenario manual",
                format="%.4f"
            ),
        },
        disabled=["variable", "unidad", "febrero_base", "abril_actual"] if modo_analisis == "Simulación manual futura" else ["variable", "unidad", "febrero_base", "abril_actual", "manual"]
    )

    st.caption(
        "Los precios por defecto de AC30 y Diésel se calculan desde el PDF cuando está disponible: "
        "**Precio AC30 = Costo AC30 / Masa AC30 Usada** y "
        "**Precio Diésel = Costo Diesel / Combustible Usado**."
    )

    st.subheader("Tabla de proveedores AC30")
    st.session_state.proveedores_ac30 = st.data_editor(
        st.session_state.proveedores_ac30,
        use_container_width=True,
        num_rows="dynamic",
        column_config={
            "precio_usd_kg": st.column_config.NumberColumn("Precio USD/kg", format="$%.4f"),
            "densidad": st.column_config.NumberColumn("Densidad", format="%.3f"),
        }
    )

with tab2:
    st.subheader("Precios de materiales por tonelada")
    st.session_state.materiales = st.data_editor(
        st.session_state.materiales,
        use_container_width=True,
        num_rows="dynamic",
        column_config={
            "precio_base_usd_ton": st.column_config.NumberColumn("Precio Base USD/ton", format="$%.4f"),
            "precio_actual_usd_ton": st.column_config.NumberColumn("Precio Actual USD/ton", format="$%.4f"),
        }
    )

with tab3:
    st.subheader("Recetas por tipo de mezcla")
    st.caption(
        "Puedes editar las recetas manualmente o actualizarlas desde un resumen ejecutivo Excel. "
        "Si una mezcla no aparece en el Excel, se conserva la receta actual; por ejemplo, MODIFICADO se mantiene si no hubo producción reciente."
    )
    st.session_state.recetas = st.data_editor(
        st.session_state.recetas,
        use_container_width=True,
        num_rows="dynamic",
        column_config={"porcentaje": st.column_config.NumberColumn("Porcentaje", format="%.2f")}
    )

with tab4:
    st.subheader("Precios de venta y márgenes")
    st.caption(
        "Aquí defines el precio real de venta por mezcla. "
        "El sistema calculará automáticamente márgenes, utilidad estimada y ajustes recomendados."
    )

    st.session_state.precios_venta = st.data_editor(
        st.session_state.precios_venta,
        use_container_width=True,
        num_rows="dynamic",
        column_config={
            "precio_venta_actual": st.column_config.NumberColumn(
                "Precio venta actual USD/ton",
                format="$%.2f"
            )
        }
    )

    analisis_comercial = calcular_analisis(
        st.session_state.parametros,
        st.session_state.materiales,
        st.session_state.recetas,
        st.session_state.precios_venta,
        tomar_eficiencia=tomar_eficiencia
    )

    st.divider()

    st.subheader("Análisis comercial por mezcla")

    # Compatibilidad de columnas según versión del análisis
    if "costo_total_actual" not in analisis_comercial.columns:
        if "costo_total_actual_usd_ton" in analisis_comercial.columns:
            analisis_comercial["costo_total_actual"] = analisis_comercial["costo_total_actual_usd_ton"]
        else:
            analisis_comercial["costo_total_actual"] = 0.0

    if "margen_usd_ton" not in analisis_comercial.columns:
        analisis_comercial["margen_usd_ton"] = (
            analisis_comercial["precio_venta_actual"] -
            analisis_comercial["costo_total_actual"]
        )

    if "margen_pct" not in analisis_comercial.columns:
        analisis_comercial["margen_pct"] = (
            analisis_comercial["margen_usd_ton"] /
            analisis_comercial["precio_venta_actual"].replace(0, 1)
        ) * 100

    if "ajuste_recomendado_usd_ton" not in analisis_comercial.columns:
        analisis_comercial["ajuste_recomendado_usd_ton"] = (
            analisis_comercial["precio_recomendado_defensivo"] -
            analisis_comercial["precio_venta_actual"]
        )

    st.dataframe(
        analisis_comercial[[
            "tipo_mezcla",
            "precio_venta_actual",
            "costo_total_actual",
            "margen_usd_ton",
            "margen_pct",
            "precio_recomendado_defensivo",
            "ajuste_recomendado_usd_ton"
        ]],
        use_container_width=True,
        column_config={
            "tipo_mezcla": "Mezcla",
            "precio_venta_actual": st.column_config.NumberColumn("Precio venta", format="$%.2f"),
            "costo_total_actual": st.column_config.NumberColumn("Costo actual", format="$%.2f"),
            "margen_usd_ton": st.column_config.NumberColumn("Margen USD/ton", format="$%.2f"),
            "margen_pct": st.column_config.NumberColumn("Margen %", format="%.2f%%"),
            "precio_recomendado_defensivo": st.column_config.NumberColumn("Precio recomendado", format="$%.2f"),
            "ajuste_recomendado_usd_ton": st.column_config.NumberColumn("Ajuste recomendado", format="$%.2f"),
        }
    )

    st.info(
        "Si el ajuste recomendado es positivo, significa que deberías subir el precio de venta para mantener el margen objetivo."
    )

# -----------------------------
# Cálculo
# -----------------------------
analisis = calcular_analisis(
    st.session_state.parametros,
    st.session_state.materiales,
    st.session_state.recetas,
    st.session_state.precios_venta,
    tomar_eficiencia=tomar_eficiencia
)

st.divider()
st.subheader("✅ Resultado recomendado por tipo de mezcla")

c1, c2, c3, c4 = st.columns(4)
c1.metric("AC30 base USD/kg", f"${get_param(st.session_state.parametros, 'Precio AC30', 'febrero_base'):.4f}")
c2.metric("AC30 actual USD/kg", f"${get_param(st.session_state.parametros, 'Precio AC30', 'manual'):.4f}")
c3.metric("Diésel base USD/gal", f"${get_param(st.session_state.parametros, 'Precio Diésel', 'febrero_base'):.4f}")
c4.metric("Diésel actual USD/gal", f"${get_param(st.session_state.parametros, 'Precio Diésel', 'manual'):.4f}")

st.caption(
    f"Comparación activa: **{mes_base} vs {mes_comparacion}**. "
    "Puedes simular cambios de proveedor AC30, diésel y agregados. "
    "El impacto se recalcula automáticamente por mezcla usando las recetas y precios editables."
)

show_cols = [
    "tipo_mezcla", "agregados_base", "agregados_actual", "impacto_agregados",
    "costo_ac30_base_usd_ton", "costo_ac30_actual_usd_ton", "impacto_ac30",
    "costo_diesel_base_usd_ton", "costo_diesel_actual_usd_ton", "impacto_diesel", "aumento_minimo_usd_ton",
    "aumento_conservador_usd_ton", "aumento_defensivo_usd_ton",
    "precio_venta_actual", "precio_recomendado_conservador", "decision"
]
st.info(
    "Modo activo: **{}**. {}".format(
        modo_eficiencia,
        "Aquí se mide el impacto combinado de precio + cambio de consumo por tonelada."
        if tomar_eficiencia
        else "Aquí se congelan los consumos del mes base y se mide solamente cuánto impacta el cambio de precio."
    )
)

st.dataframe(
    analisis[show_cols].style.format({
        "agregados_base": "${:,.2f}",
        "agregados_actual": "${:,.2f}",
        "impacto_agregados": "${:,.2f}",
        "costo_ac30_base_usd_ton": "${:,.2f}",
        "costo_ac30_actual_usd_ton": "${:,.2f}",
        "impacto_ac30": "${:,.2f}",
        "costo_diesel_base_usd_ton": "${:,.2f}",
        "costo_diesel_actual_usd_ton": "${:,.2f}",
        "impacto_diesel": "${:,.2f}",
        "aumento_minimo_usd_ton": "${:,.2f}",
        "aumento_conservador_usd_ton": "${:,.2f}",
        "aumento_defensivo_usd_ton": "${:,.2f}",
        "precio_venta_actual": "${:,.2f}",
        "precio_recomendado_conservador": "${:,.2f}",
    }),
    use_container_width=True
)

st.subheader("📈 Gráfico de aumento recomendado")
chart_df = analisis.set_index("tipo_mezcla")[["aumento_minimo_usd_ton", "aumento_conservador_usd_ton", "aumento_defensivo_usd_ton"]]
st.bar_chart(chart_df)

st.subheader("📋 Lectura rápida")
for _, row in analisis.iterrows():
    st.write(
        f"**{row['tipo_mezcla']}**: aumento mínimo **${row['aumento_minimo_usd_ton']:.2f}/ton**, "
        f"conservador **${row['aumento_conservador_usd_ton']:.2f}/ton**, defensivo **${row['aumento_defensivo_usd_ton']:.2f}/ton**."
    )

excel_bytes = to_excel_bytes(st.session_state.parametros, st.session_state.materiales, st.session_state.recetas, st.session_state.proveedores_ac30, st.session_state.meses_disponibles, analisis)
st.download_button(
    label="⬇️ Descargar análisis en Excel",
    data=excel_bytes,
    file_name=f"analisis_precio_vs_eficiencia_DMI_{mes_base.replace(' ', '_').replace('/', '-')}_vs_{mes_comparacion.replace(' ', '_').replace('/', '-')}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
