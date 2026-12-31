"""Monitor de mercados - version 1
Seccion 1: los que mas suben y mas bajan en el periodo elegido.
Fuente: Yahoo Finance via yfinance (no oficial).
"""
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st
import yfinance as yf

# ---------------------------------------------------------------
# 1. QUE SE MONITOREA  (para agregar un activo, agrega una linea)
# ---------------------------------------------------------------
# nombre: [codigos en orden de preferencia, segun el Excel (col. C, D, E...)]
# Se usa el primero que tenga datos. "^" = indice; sin "^" = ETF.
RENTA_VARIABLE = {
    "Sectores": {
        "Information Technology": ["XLK", "VGT"],
        "Financials": ["XLF", "VFH"],
        "Health Care": ["XLV", "VHT"],
        "Consumer Discretionary": ["XLY", "VCR"],
        "Communication Services": ["XLC", "VOX"],
        "Industrials": ["XLI", "VIS"],
        "Consumo Básico": ["XLP", "VDC"],
        "Energía": ["XLE", "VDE"],
        "Servicios Públicos": ["XLU", "VPU"],
        "Real Estate": ["XLRE", "VNQ"],
        "Materials": ["XLB", "VAW"],
    },
    "Factores": {
        "Growth": ["IWF", "VUG"],
        "Value": ["VLUE", "VTV"],
        "Quality": ["QUAL", "SPHQ"],
        "Momentum": ["MTUM", "PDP"],
        "Size (Small Cap)": ["IWM"],
        "Low Volatility": ["USMV"],
    },
    "Market Cap": {
        "Mega Cap": ["^OEX", "OEF", "MGC", "XLG"],
        "Large Cap": ["^GSPC", "VOO", "SPY"],
        "Mid Cap": ["^MID", "IJH", "VO", "MDY"],
        "Small Cap": ["^RUT", "IWM", "VB", "IJR"],
        "Micro Cap": ["IWC"],
    },
    "Desarrollo": {
        "Global Total (Des + Emer)": ["VT", "ACWI"],
        "Desarrollados ex EE.UU.": ["VEA", "EFA"],
        "Emergentes": ["VWO", "IEMG"],
        "Frontera": ["FM", "FRN"],
    },
    "Ciclo": {
        "Cíclicos": ["XLY", "XLI", "XLB", "SMH"],
        "Defensivos": ["XLP", "XLV", "XLU", "DEF"],
        "Sensibles a tasas de interés": ["^BKX", "VNQ", "XLRE", "KRE"],
        "Materias primas (inflación)": ["XLE", "GUNR", "GDX"],
        "Crecimiento secular": ["^NDX", "QQQ"],
    },
    "Temática": {
        "IA y Robótica": ["BOTZ", "ROBO", "AIQ"],
        "Transición energética y minerales": ["ICLN", "LIT", "URNM"],
        "Ciberseguridad y Defensa": ["HACK", "CIBR", "ITA"],
        "Biotecnología": ["^BTK", "^NBI", "IBB", "XBI"],
        "Fintech y Economía Digital": ["FINX", "ARKF", "BLOK"],
        "Infraestructura y Recursos": ["CGW", "PHO", "IGF", "MOO"],
    },
    "Geografía": {
        "Norteamérica": ["VOO", "SPY", "EWC", "VTI"],
        "Europa": ["^STOXX", "^STOXX50E", "VGK", "IEUR", "FEZ"],
        "Asia-Pacífico": ["VPL", "AAXJ", "EWJ", "MCHI"],
        "Sudeste Asiático (ASEAN)": ["ASEA", "EWS", "EIDO"],
        "Latinoamérica": ["ILF", "EWZ", "EWW"],
        "Medio Oriente y N. de África": ["KSA", "UAE", "EIS", "GULF"],
        "África Subsahariana": ["AFK", "EZA"],
    },
}

# indices que no cotizan en dolares: se convierten con esta tasa
EN_OTRA_MONEDA = {"^STOXX": "EUR=X", "^STOXX50E": "EUR=X"}

# Yahoo cotiza estas como "unidades de la moneda por 1 USD"
MONEDAS = {
    "Peso colombiano": "COP=X", "Peso mexicano": "MXN=X",
    "Real brasileño": "BRL=X", "Peso argentino": "ARS=X",
    "Peso chileno": "CLP=X", "Sol peruano": "PEN=X",
    "Euro": "EUR=X", "Libra esterlina": "GBP=X",
    "Franco suizo": "CHF=X", "Yen japonés": "JPY=X",
    "Yuan chino": "CNY=X", "Won coreano": "KRW=X",
    "Rupia india": "INR=X", "Lira turca": "TRY=X",
    "Dólar canadiense": "CAD=X", "Dólar australiano": "AUD=X",
}

# Futuros: el cambio de contrato puede distorsionar un poco la variacion
COMMODITIES = {
    "Oro": "GC=F", "Plata": "SI=F", "Platino": "PL=F", "Cobre": "HG=F",
    "Petróleo WTI": "CL=F", "Petróleo Brent": "BZ=F", "Gas natural": "NG=F",
    "Maíz": "ZC=F", "Trigo": "ZW=F", "Soya": "ZS=F",
    "Café": "KC=F", "Azúcar": "SB=F", "Cacao": "CC=F",
}

# Sui, Polygon y Hyperliquid llevan un numero en su codigo de Yahoo
CRIPTO = {
    "Bitcoin": "BTC-USD",
    "Ethereum": "ETH-USD",
    "BNB": "BNB-USD",
    "Solana": "SOL-USD",
    "XRP": "XRP-USD",
    "Cardano": "ADA-USD",
    "TRON": "TRX-USD",
    "Chainlink": "LINK-USD",
    "Avalanche": "AVAX-USD",
    "Hyperliquid": "HYPE32196-USD",
    "Sui": "SUI20947-USD",
    "Polygon": "POL28321-USD",
}


# Cuanto hay que retroceder desde el ultimo dato
PERIODOS = {
    "Último día": None,
    "Último mes": pd.DateOffset(months=1),
    "Últimos 3 meses": pd.DateOffset(months=3),
    "Últimos 6 meses": pd.DateOffset(months=6),
    "YTD (año corrido)": None,
    "Último año": pd.DateOffset(years=1),
    "Últimos 5 años": pd.DateOffset(years=5),
}


# ---------------------------------------------------------------
# 2. DATOS Y CALCULOS
# ---------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner="Descargando datos...")
def descargar(codigos):
    """Precios de cierre desde hace 6 anios (para medir 5 anios)."""
    datos = yf.download(
        list(codigos),
        start=f"{date.today().year - 6}-12-15",
        auto_adjust=False,
        progress=False,
    )
    if datos.empty:
        # Al lanzar un error, Streamlit no guarda el fallo en memoria
        raise RuntimeError("Yahoo no devolvió datos")
    return datos["Close"]


def variacion(serie, periodo):
    """% entre el precio base del periodo y el ultimo dato disponible."""
    serie = serie.dropna()
    # se descartan series vacias o sin datos en los ultimos 15 dias
    if serie.empty or (pd.Timestamp(date.today()) - serie.index[-1]).days > 15:
        return None
    fecha = serie.index[-1]

    if periodo == "Último día":
        anteriores = serie.iloc[:-1]
    elif periodo == "YTD (año corrido)":
        anteriores = serie[serie.index.year < fecha.year]
    else:
        anteriores = serie[serie.index <= fecha - PERIODOS[periodo]]
    if anteriores.empty:
        return None

    var = (serie.iloc[-1] / anteriores.iloc[-1] - 1) * 100
    return var, anteriores.index[-1], fecha


def fila(nombre, serie, periodo):
    resultado = variacion(serie, periodo)
    if resultado is None:
        return None
    var, desde, hasta = resultado
    return {"Activo": nombre, "Variación %": var,
            "Desde": desde.date(), "Último dato": hasta.date()}


def tabla_renta_variable(seccion, periodo):
    """Una fila por componente, usando el primer codigo que tenga datos."""
    grupo = RENTA_VARIABLE[seccion]
    codigos = {c for lista in grupo.values() for c in lista}
    codigos |= {EN_OTRA_MONEDA[c] for c in codigos if c in EN_OTRA_MONEDA}
    precios = descargar(tuple(sorted(codigos)))

    filas = []
    for nombre, lista in grupo.items():
        for codigo in lista:
            if codigo not in precios:
                continue
            serie = precios[codigo].dropna()
            if codigo in EN_OTRA_MONEDA:
                tasa = precios[EN_OTRA_MONEDA[codigo]].dropna()
                serie = serie / tasa.reindex(serie.index, method="ffill")
                serie = serie.dropna()
            # sin datos recientes: se prueba el siguiente codigo
            if serie.empty or variacion(serie, "Último día") is None:
                continue
            f = fila(nombre, serie, periodo)
            if f:
                f["Código usado"] = codigo
                f["Tipo"] = "Índice" if codigo.startswith("^") else "ETF"
                filas.append(f)
            break
    return pd.DataFrame(filas)


def tabla_simple(activos, periodo, es_moneda=False):
    precios = descargar(tuple(sorted(activos.values())))
    filas = []
    for nombre, codigo in activos.items():
        if codigo not in precios:
            continue
        serie = precios[codigo]
        if es_moneda:
            serie = 1 / serie  # positivo = la moneda se fortalecio vs USD
        filas.append(fila(nombre, serie, periodo))
    return pd.DataFrame([f for f in filas if f])


# ---------------------------------------------------------------
# 3. PANTALLA
# ---------------------------------------------------------------
def mostrar(titulo, tabla, total):
    st.subheader(titulo)
    if tabla.empty:
        st.warning("No llegaron datos. Intenta de nuevo en unos minutos.")
        return
    tabla = tabla.sort_values("Variación %", ascending=False)

    n = min(3, len(tabla) // 2)
    arriba, abajo = st.columns(2)
    for columna, rotulo, parte in (
        (arriba, "Los 3 mejores", tabla.head(n)),
        (abajo, "Los 3 peores", tabla.tail(n).iloc[::-1]),
    ):
        columna.markdown(f"**{rotulo}**")
        for _, f in parte.iterrows():
            columna.metric(f["Activo"], f"{f['Variación %']:+.1f}%")

    grafico = px.bar(
        tabla, x="Variación %", y="Activo", orientation="h",
        color="Variación %", color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
    )
    grafico.update_layout(
        height=120 + 26 * len(tabla), coloraxis_showscale=False,
        yaxis={"autorange": "reversed", "title": None},
    )
    st.plotly_chart(grafico)

    with st.expander(f"Ver datos ({len(tabla)} de {total} activos)"):
        st.dataframe(tabla, hide_index=True)
        st.download_button(
            "Descargar para Excel (CSV)",
            tabla.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
            file_name=f"{titulo}.csv",
            mime="text/csv",
        )


st.set_page_config(page_title="Monitor de mercados", layout="wide")
st.title("Monitor de mercados")

periodo = st.sidebar.radio("Periodo", list(PERIODOS), index=4)
if st.sidebar.button("Actualizar datos"):
    st.cache_data.clear()

st.caption(f"Periodo: {periodo}")

def cargar(titulo, crear, total):
    try:
        mostrar(titulo, crear(), total)
    except Exception as error:
        st.error(f"No se pudo cargar {titulo}: {error}")


renta, monedas, commodities, cripto = st.tabs(
    ["Renta Variable", "Monedas", "Commodities", "Cripto"]
)

with renta:
    seccion = st.radio(
        "Sección", list(RENTA_VARIABLE), horizontal=True,
        label_visibility="collapsed",
    )
    cargar(
        seccion,
        lambda: tabla_renta_variable(seccion, periodo),
        len(RENTA_VARIABLE[seccion]),
    )
with monedas:
    cargar("Monedas frente al dólar",
           lambda: tabla_simple(MONEDAS, periodo, True), len(MONEDAS))
with commodities:
    cargar("Commodities",
           lambda: tabla_simple(COMMODITIES, periodo), len(COMMODITIES))
with cripto:
    cargar("Criptomonedas",
           lambda: tabla_simple(CRIPTO, periodo), len(CRIPTO))

st.caption(
    "Fuente: Yahoo Finance. Variación de precio del periodo elegido. "
    "Renta variable en USD, sin incluir dividendos. "
    "Verifica las cifras antes de tomar decisiones."
)
