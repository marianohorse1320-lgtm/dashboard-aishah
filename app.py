"""Dashboard de ventas, stock y compras — Mercado Libre (Aishah · indumentaria)."""
import base64
import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

from calculos import (ESTADOS, TZ, calcular_rotacion, foto_grande, pesos, preparar, ventas_diarias, ventas_mensuales)
from demo import datos_demo

ASSETS = Path(__file__).parent / "assets"
LOGO = ASSETS / "logo_aishah.png"
ICONO = ASSETS / "icono_aishah.png"

st.set_page_config(page_title="Aishah · Ventas y compras", page_icon=str(ICONO) if ICONO.exists() else "👗",
                   layout="wide", initial_sidebar_state="auto")
if LOGO.exists():
    st.logo(str(LOGO), size="large", icon_image=str(ICONO))

# ----------------------------------------------------------------- tema claro / nocturno
try:
    OSCURO = st.context.theme.type == "dark"
except Exception:  # noqa: BLE001
    OSCURO = False

ORO = "#C9A24A" if OSCURO else "#BE9637"           # dorado Aishah
FUERTE = "#EDE6D8" if OSCURO else "#2F2A24"        # barras principales
SUAVE = "#4A4237" if OSCURO else "#E6DCC6"         # barras secundarias
GRILLA = "rgba(160,160,160,0.18)"
PLANTILLA = "plotly_dark" if OSCURO else "plotly_white"


def icono_b64():
    try:
        return base64.b64encode(ICONO.read_bytes()).decode()
    except OSError:
        return ""


st.markdown(f"""
<style>
  .block-container {{padding-top: 2.6rem; padding-bottom: 2rem;}}
  div[data-testid="stMetric"] {{background: rgba(190,150,55,0.06); border: 1px solid rgba(160,160,160,0.25);
                                border-radius: 12px; padding: 14px 16px;}}
  div[data-testid="stMetricLabel"] p {{opacity: .75; font-size: 0.85rem;}}
  .cabecera {{display: flex; align-items: center; gap: 14px; margin-bottom: .2rem;}}
  .cabecera img {{width: 56px; height: 56px;}}
  .cabecera span {{font-size: 2.2rem; font-weight: 700; line-height: 1.15;}}
  .franja {{height: 6px; background: {ORO}; border-radius: 3px; margin: .3rem 0 1.1rem 0; width: 90px;}}
  .nota {{opacity: .75; font-size: 0.85rem;}}

  /* ---------- Celular (iPhone 15 Pro Max: 430 px de ancho) ---------- */
  @media (max-width: 640px) {{
    .block-container {{padding: 4rem 0.7rem 3rem 0.7rem;}}
    .cabecera img {{width: 40px; height: 40px;}}
    .cabecera span {{font-size: 1.45rem;}}
    .franja {{margin-bottom: .7rem;}}
    h2, h3 {{font-size: 1.15rem !important;}}
    div[data-testid="stMetric"] {{padding: 10px 12px;}}
    div[data-testid="stMetricValue"] {{font-size: 1.35rem !important;}}
    div[data-testid="stMetricLabel"] p {{font-size: 0.78rem;}}
    /* las tarjetas de números van de a 2 por fila */
    .st-key-kpis [data-testid="stHorizontalBlock"], .st-key-kpis_compra [data-testid="stHorizontalBlock"]
      {{flex-direction: row !important; flex-wrap: wrap !important; gap: .5rem !important;}}
    .st-key-kpis [data-testid="stColumn"], .st-key-kpis_compra [data-testid="stColumn"]
      {{min-width: calc(50% - .5rem) !important; flex: 1 1 calc(50% - .5rem) !important; width: calc(50% - .5rem) !important;}}
    /* pestañas más compactas y deslizables */
    .stTabs [data-baseweb="tab-list"], .stTabs [role="tablist"] {{gap: .2rem; overflow-x: auto;}}
    .stTabs button p {{font-size: .85rem;}}
    .nota {{font-size: .8rem;}}
  }}
</style>
""", unsafe_allow_html=True)


def secreto(nombre, defecto=None):
    try:
        return st.secrets[nombre]
    except Exception:  # noqa: BLE001
        return defecto


URL = secreto("APPS_SCRIPT_URL")
API_KEY = secreto("API_KEY")
PASSWORD = secreto("DASHBOARD_PASSWORD")
DEMO = not URL

# ----------------------------------------------------------------- acceso
if PASSWORD and not st.session_state.get("autenticado"):
    if LOGO.exists():
        st.image(str(LOGO), width=140)
    st.title("Ventas y compras")
    with st.form("login"):
        clave = st.text_input("Contraseña", type="password",
                              help="La contraseña del dashboard. Si no la recordás, está guardada en Streamlit › "
                                   "Settings › Secrets (línea DASHBOARD_PASSWORD).")
        if st.form_submit_button("Entrar", type="primary"):
            if clave == PASSWORD:
                st.session_state.autenticado = True
                st.rerun()
            st.error("Contraseña incorrecta")
    st.stop()


# ----------------------------------------------------------------- datos
def llamar(accion, **extra):
    r = requests.post(URL, json={"action": accion, "key": API_KEY, **extra}, timeout=330)
    r.raise_for_status()
    try:
        d = r.json()
    except ValueError:
        raise RuntimeError("La planilla no respondió bien. Revisá que la implementación tenga acceso 'Cualquier persona'.")
    if not d.get("ok"):
        raise RuntimeError(d.get("error", "Error desconocido"))
    return d


@st.cache_data(ttl=900, show_spinner="Cargando datos…")
def cargar_remoto():
    return llamar("datos")


def obtener_datos():
    if DEMO:
        if "demo" not in st.session_state:
            st.session_state.demo = datos_demo()
        return st.session_state.demo
    return cargar_remoto()


def guardar(accion, campo, valor):
    if DEMO:
        st.session_state.demo[campo] = valor
        return
    if accion == "guardarConfig":
        llamar(accion, config=valor)
    else:
        llamar(accion, filas=valor)
    cargar_remoto.clear()


def registros(df):
    """DataFrame → lista de dicts apta para JSON (sin NaN)."""
    return df.astype(object).where(pd.notna(df), "").to_dict("records")


def estilo_grafico(fig, alto, **extra):
    fig.update_layout(template=PLANTILLA, height=alto, margin=dict(l=0, r=0, t=10, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", separators=",.", **extra)
    fig.update_yaxes(gridcolor=GRILLA)
    fig.update_xaxes(gridcolor=GRILLA)
    return fig


try:
    datos = obtener_datos()
except Exception as e:  # noqa: BLE001
    st.error(f"No pude leer los datos de la planilla: {e}")
    st.stop()

ventas, stock, productos, proveedores, cfg = preparar(datos)
hoy = pd.Timestamp.now(tz=TZ)
rot = calcular_rotacion(ventas, stock, productos, cfg, hoy=hoy)
lista_proveedores = proveedores["Proveedor"].tolist()

# ----------------------------------------------------------------- barra lateral
with st.sidebar:
    st.markdown("### Mercado Libre")
    st.caption(f"Última sincronización: **{datos.get('actualizado') or '—'}**")
    if DEMO:
        st.info("Modo demostración: estás viendo datos de ejemplo. Se conecta a la planilla cargando los *Secrets*.")
    else:
        if st.button("🔄 Traer ventas y stock de ML", width="stretch",
                     help="Consulta Mercado Libre en este momento (tarda hasta un par de minutos). "
                          "Igual se actualiza sola todos los días a las 7."):
            with st.spinner("Consultando Mercado Libre…"):
                try:
                    llamar("sincronizar")
                    cargar_remoto.clear()
                    st.success("Listo")
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(str(e))
    st.divider()
    filtro_prov = st.multiselect(
        "Proveedor", ["(sin proveedor)"] + lista_proveedores, placeholder="Todos",
        help="Filtra todas las pestañas por proveedor. Dejalo vacío para ver todos. "
             "\"(sin proveedor)\" muestra los productos a los que todavía no les cargaste proveedor.")
    busqueda = st.text_input(
        "Buscar producto o SKU", placeholder="Ej: vestido lino",
        help="Escribí parte del nombre del producto, del color o talle, o del SKU. Filtra todas las pestañas.")
    st.divider()
    st.caption(
        f"Compra cada **{cfg['frecuencia_compra_dias']} días** · demora **{cfg['demora_entrega_dias']}** · "
        f"colchón **{cfg['stock_seguridad_dias']}** · rotación con los últimos **{cfg['ventana_analisis_dias']} días**"
    )
    st.caption("🌙 **Modo nocturno:** se activa solo si el celular o la compu están en modo oscuro. "
               "También se puede elegir en el menú **⋮ › Settings › Theme**.")


def filtrar(df):
    out = df
    if filtro_prov:
        sel = [("" if p == "(sin proveedor)" else p) for p in filtro_prov]
        out = out[out["Proveedor"].isin(sel)]
    if busqueda:
        b = busqueda.lower()
        out = out[out["Producto"].str.lower().str.contains(b, regex=False) | out["SKU"].str.lower().str.contains(b, regex=False)]
    return out


rot_f = filtrar(rot)

ic = icono_b64()
img_html = '<img src="data:image/png;base64,' + ic + '">' if ic else ""
st.markdown('<div class="cabecera">' + img_html + '<span>Ventas, stock y compras</span></div>'
            '<div class="franja"></div>', unsafe_allow_html=True)

tab_res, tab_rot, tab_com, tab_cos, tab_cfg = st.tabs(
    ["📊 Resumen", "🔄 Rotación", "🛒 Compras", "💲 Costos y proveedores", "⚙️ Configuración"])

# ================================================================= RESUMEN
with tab_res:
    mens = ventas_mensuales(ventas, productos)
    mes_act = hoy.strftime("%Y-%m")
    fila = lambda m: mens[mens["Mes"] == m].iloc[0] if (mens["Mes"] == m).any() else None  # noqa: E731
    a = fila(mes_act)

    # Comparación justa: este mes hasta hoy vs. el mes pasado hasta el mismo día
    pag = ventas[ventas["Estado"] == "Pagada"]
    ini_ant = hoy.replace(day=1) - pd.offsets.MonthBegin(1)
    mismo_dia_ant = pag[(pag["Fecha"] >= ini_ant) & (pag["Fecha"] < ini_ant + (hoy - hoy.replace(day=1)))]["Subtotal"].sum()
    fact_act = a["Facturación"] if a is not None else 0
    delta = f"{(fact_act / mismo_dia_ant - 1):+.0%} vs. mes pasado" if mismo_dia_ant else None
    riesgo = rot[rot["Estado"].isin(["🔴 Sin stock", "🟠 Urgente"])]

    with st.container(key="kpis"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Facturación del mes", pesos(fact_act), delta,
                  help="Ventas pagadas del mes en curso. La variación compara contra el mes pasado hasta el mismo día.")
        c2.metric("Unidades del mes", f"{int(a['Unidades']) if a is not None else 0:,}".replace(",", "."),
                  help="Prendas vendidas (pagadas) en el mes en curso.")
        gan = a["Ganancia"] if a is not None else None
        c3.metric("Ganancia estimada", pesos(gan) if gan is not None and pd.notna(gan) else "Faltan costos",
                  help="Facturación − comisión de ML − costo de la mercadería, solo de los productos que tienen costo "
                       "cargado. No descuenta envíos ni impuestos.")
        c4.metric("Sin stock o por agotarse", len(riesgo),
                  help="Productos que se venden y no llegan a la próxima compra.")

    izq, der = st.columns([3, 2])
    with izq:
        st.subheader("Facturación por mes")
        ult = mens.tail(12)
        fig = go.Figure()
        fig.add_bar(x=ult["Mes"], y=ult["Facturación"], name="Facturación", marker_color=FUERTE,
                    hovertemplate="%{x}<br>$ %{y:,.0f}<extra></extra>")
        if ult["Ganancia"].notna().any():
            fig.add_scatter(x=ult["Mes"], y=ult["Ganancia"], name="Ganancia estimada", mode="lines+markers",
                            line=dict(color=ORO, width=3), hovertemplate="%{x}<br>$ %{y:,.0f}<extra></extra>")
        estilo_grafico(fig, 300, legend=dict(orientation="h", y=1.12), yaxis_tickprefix="$ ")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with der:
        st.subheader("Últimos 60 días")
        dia = ventas_diarias(ventas, 60, hoy)
        dia["Promedio 7 días"] = dia["Facturación"].rolling(7, min_periods=1).mean()
        fig2 = go.Figure()
        fig2.add_bar(x=dia["Día"], y=dia["Facturación"], marker_color=SUAVE, name="Por día",
                     hovertemplate="%{x|%d/%m}<br>$ %{y:,.0f}<extra></extra>")
        fig2.add_scatter(x=dia["Día"], y=dia["Promedio 7 días"], mode="lines", line=dict(color=ORO, width=3),
                         name="Promedio 7 días", hovertemplate="%{x|%d/%m}<br>$ %{y:,.0f}<extra></extra>")
        estilo_grafico(fig2, 300, showlegend=False, yaxis_tickprefix="$ ")
        st.plotly_chart(fig2, width="stretch", config={"displayModeBar": False})

    izq, der = st.columns(2)
    with izq:
        st.subheader(f"Más vendidos ({cfg['ventana_analisis_dias']} días)")
        top = rot_f[rot_f["Vendidas"] > 0].nlargest(10, "Facturación")[["Foto", "Ver foto", "Producto", "Vendidas", "Facturación"]]
        st.dataframe(top, hide_index=True, width="stretch", row_height=48, column_config={
            "Foto": st.column_config.ImageColumn("Foto", width="small",
                                                 help="Foto de la publicación en Mercado Libre. Pasá el mouse "
                                                      "(o tocá) la foto para verla más grande."),
            "Ver foto": st.column_config.LinkColumn(
                "Ampliar", display_text="🔍 Ver", width="small",
                help="Abre la foto en tamaño grande, en otra pestaña."),
            "Facturación": st.column_config.NumberColumn("Facturación ($)", format="localized"),
            "Vendidas": st.column_config.NumberColumn("Unidades"),
        })
    with der:
        st.subheader("Atención")
        if riesgo.empty:
            st.success("Ningún producto con venta está por quedarse sin stock.")
        else:
            st.dataframe(filtrar(riesgo)[["Foto", "Ver foto", "Estado", "Producto", "Stock", "Días de stock", "Sugerido"]],
                         hide_index=True, width="stretch", row_height=48, column_config={
            "Foto": st.column_config.ImageColumn("Foto", width="small",
                                                 help="Foto de la publicación en Mercado Libre. Pasá el mouse "
                                                      "(o tocá) la foto para verla más grande."),
            "Ver foto": st.column_config.LinkColumn(
                "Ampliar", display_text="🔍 Ver", width="small",
                help="Abre la foto en tamaño grande, en otra pestaña."),
                             "Días de stock": st.column_config.NumberColumn(format="%.0f"),
                             "Sugerido": st.column_config.NumberColumn("Comprar"),
                         })

# ================================================================= ROTACIÓN
with tab_rot:
    st.markdown(
        f'<p class="nota">Venta diaria = unidades pagadas en los últimos {cfg["ventana_analisis_dias"]} días ÷ días '
        'analizados. Si el producto está <b>sin stock</b>, esos días se cuentan hacia atrás desde su <b>última venta</b> '
        '(los días sin stock no bajan el promedio). Si es nuevo, se cuentan solo desde su primera venta. '
        '<b>Rotación</b>: Alta = los productos que hacen el 80% de las unidades vendidas, Media = el 15% siguiente, '
        'Baja = el resto.</p>', unsafe_allow_html=True)
    estados_sel = st.pills(
        "Estado", ESTADOS, selection_mode="multi", default=ESTADOS,
        help="Tocá un estado para mostrarlo u ocultarlo. 🔴 sin stock · 🟠 se agota antes de que llegue la próxima "
             "compra · 🟡 hay que comprar en esta vuelta · 🟢 alcanza · ⚪ sin ventas en el período · "
             "⛔ marcado como discontinuado · ⚫ ya no tiene publicación.")
    simple = st.toggle("Vista simple (ideal para el celular)", value=False,
                       help="Muestra solo las columnas principales: estado, producto, stock, venta diaria, días de "
                            "stock y cuánto comprar.")
    vista = rot_f[rot_f["Estado"].isin(estados_sel or ESTADOS)].copy()
    vista["Días de stock"] = vista["Días de stock"].replace(float("inf"), None)
    if simple:
        cols = ["Foto", "Ver foto", "Estado", "Producto", "Stock", "Venta diaria", "Días de stock", "Sugerido", "SKU ML"]
    else:
        cols = ["Foto", "Ver foto", "Estado", "SKU ML", "Producto", "Proveedor", "Rotación", "Stock", "Vendidas", "Venta diaria",
                "Días de stock", "Última venta", "Sugerido", "Precio prom. venta", "Costo", "Ganancia unitaria",
                "Margen %"]
    st.dataframe(
        vista[cols], hide_index=True, width="stretch", height=560, row_height=48,
        column_config={
            "Foto": st.column_config.ImageColumn("Foto", width="small",
                                                 help="Foto de la publicación en Mercado Libre. Pasá el mouse "
                                                      "(o tocá) la foto para verla más grande."),
            "Ver foto": st.column_config.LinkColumn(
                "Ampliar", display_text="🔍 Ver", width="small",
                help="Abre la foto en tamaño grande, en otra pestaña."),
            "SKU ML": st.column_config.LinkColumn(
                "SKU 🔗", display_text=r"#sku=(.*)$",
                help="Tocá el SKU para abrir la publicación en Mercado Libre."),
            "Vendidas": st.column_config.NumberColumn(f"Vendidas ({cfg['ventana_analisis_dias']} d)"),
            "Venta diaria": st.column_config.NumberColumn(format="%.2f"),
            "Última venta": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Sugerido": st.column_config.NumberColumn("Comprar"),
            "Días de stock": st.column_config.ProgressColumn(
                format="%.0f días", min_value=0,
                max_value=max(60, int(cfg["frecuencia_compra_dias"]) * 3)),
            "Precio prom. venta": st.column_config.NumberColumn("Precio prom. ($)", format="localized"),
            "Costo": st.column_config.NumberColumn("Costo ($)", format="localized"),
            "Ganancia unitaria": st.column_config.NumberColumn("Ganancia x unidad ($)", format="localized",
                                                               help="Precio − comisión ML − costo"),
            "Margen %": st.column_config.NumberColumn(format="percent"),
        })
    st.download_button("⬇️ Descargar tabla (CSV)", vista.to_csv(index=False).encode("utf-8-sig"),
                       "rotacion_por_sku.csv", "text/csv")

# ================================================================= COMPRAS
with tab_com:
    cobertura = cfg["frecuencia_compra_dias"] + cfg["demora_entrega_dias"] + cfg["stock_seguridad_dias"]
    st.markdown(
        f'<p class="nota">La compra sugerida cubre <b>{cobertura} días</b> de venta '
        f'({cfg["frecuencia_compra_dias"]} hasta la próxima compra + {cfg["demora_entrega_dias"]} de demora + '
        f'{cfg["stock_seguridad_dias"]} de colchón), descuenta el stock actual y se redondea al múltiplo de compra '
        'de cada producto. Los <b>discontinuados</b> no se sugieren. Podés corregir las cantidades antes de '
        'descargar el pedido.</p>', unsafe_allow_html=True)

    comp = rot_f[rot_f["Sugerido"] > 0].copy()
    if comp.empty:
        st.success("Con el stock actual no hace falta comprar nada en esta vuelta. 🎉")
    else:
        sin_costo = comp["Costo"].isna().sum()
        sin_prov = (comp["Proveedor"] == "").sum()
        total = comp["Inversión"].sum()
        with st.container(key="kpis_compra"):
            c1, c2, c3 = st.columns(3)
            c1.metric("Dinero a disponer", pesos(total),
                      help="Suma de cantidad sugerida × costo. Solo incluye productos con costo cargado.")
            c2.metric("Productos a comprar", len(comp))
            c3.metric("Unidades", f"{int(comp['Sugerido'].sum()):,}".replace(",", "."))
        if sin_costo or sin_prov:
            st.warning(f"{sin_costo} producto(s) sin costo y {sin_prov} sin proveedor: el total no los incluye completos. "
                       "Cargalos en la pestaña **Costos y proveedores**.")

        por_prov = (comp.assign(Proveedor=comp["Proveedor"].replace("", "(sin proveedor)"))
                    .groupby("Proveedor")["Inversión"].sum().sort_values())
        fig3 = px.bar(por_prov, orientation="h", color_discrete_sequence=[ORO])
        fig3.update_traces(hovertemplate="%{y}<br>$ %{x:,.0f}<extra></extra>", texttemplate="$ %{x:,.0f}",
                           textposition="outside")
        estilo_grafico(fig3, 60 + 45 * len(por_prov), showlegend=False, xaxis_title=None, yaxis_title=None,
                       xaxis_visible=False, xaxis_range=[0, max(por_prov.max(), 1) * 1.35])
        st.plotly_chart(fig3, width="stretch", config={"displayModeBar": False})

        pedidos = []
        comp["_prov"] = comp["Proveedor"].replace("", "(sin proveedor)")
        orden_prov = sorted(comp["_prov"].unique(),
                            key=lambda x: (x == "(sin proveedor)", -comp.loc[comp["_prov"] == x, "Inversión"].sum()))
        for prov in orden_prov:
            grupo = comp[comp["_prov"] == prov]
            with st.expander(f"**{prov}** — {pesos(grupo['Inversión'].sum())} · {len(grupo)} productos",
                             expanded=len(comp) < 30):
                editado = st.data_editor(
                    grupo[["Foto", "Ver foto", "Estado", "Producto", "Sugerido", "Stock", "Venta diaria", "Días de stock", "Última venta",
                           "Costo", "SKU ML", "SKU"]]
                    .assign(**{"Días de stock": grupo["Días de stock"].replace(float("inf"), None)}),
                    key=f"pedido_{prov}", hide_index=True, width="stretch", row_height=48,
                    disabled=["Foto", "Ver foto", "Estado", "SKU ML", "SKU", "Producto", "Stock", "Venta diaria", "Días de stock", "Última venta", "Costo"],
                    column_config={
                "Foto": st.column_config.ImageColumn("Foto", width="small",
                                                     help="Foto de la publicación en Mercado Libre. Pasá el mouse "
                                                          "(o tocá) la foto para verla más grande."),
            "Ver foto": st.column_config.LinkColumn(
                "Ampliar", display_text="🔍 Ver", width="small",
                help="Abre la foto en tamaño grande, en otra pestaña."),
                        "Producto": st.column_config.TextColumn(width="medium"),
                        "SKU ML": st.column_config.LinkColumn(
                "SKU 🔗", display_text=r"#sku=(.*)$",
                help="Tocá el SKU para abrir la publicación en Mercado Libre."),
                        "SKU": None,
                        "Venta diaria": st.column_config.NumberColumn(format="%.2f"),
                        "Días de stock": st.column_config.NumberColumn(format="%.0f"),
                        "Última venta": st.column_config.DateColumn(format="DD/MM/YYYY"),
                        "Sugerido": st.column_config.NumberColumn(
                            "Comprar ✏️", min_value=0, step=1,
                            help="Cantidad a pedir. Viene calculada, pero la podés cambiar: tocá la celda y escribí "
                                 "otro número. Poné 0 para no pedir ese producto."),
                        "Costo": st.column_config.NumberColumn("Costo ($)", format="localized"),
                    })
                editado["Subtotal"] = editado["Sugerido"] * editado["Costo"]
                st.markdown(f"**Total {prov}: {pesos(editado['Subtotal'].sum())}**")
                pedidos.append(editado.assign(Proveedor=prov))

        pedido = pd.concat(pedidos)
        pedido = pedido[pedido["Sugerido"] > 0][["Proveedor", "SKU", "Producto", "Sugerido", "Costo", "Subtotal"]]
        pedido = pedido.rename(columns={"Sugerido": "Cantidad"})
        st.markdown(f"### Total del pedido: {pesos(pedido['Subtotal'].sum())}")
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            for prov, g in pedido.groupby("Proveedor"):
                g.drop(columns="Proveedor").to_excel(xw, sheet_name=str(prov)[:31], index=False)
        st.download_button("⬇️ Descargar pedido (Excel, una hoja por proveedor)", buf.getvalue(),
                           f"pedido_{hoy:%Y-%m-%d}.xlsx", type="primary")

# ================================================================= COSTOS Y PROVEEDORES
with tab_cos:
    with st.container():
        st.subheader("Productos")
        st.markdown('<p class="nota">Completá las columnas con ✏️. Tocá el <b>(?)</b> de cada columna para ver qué va. '
                    'Al terminar, tocá <b>Guardar productos</b>.</p>', unsafe_allow_html=True)
        base = productos.copy()
        base["Proveedor"] = base["Proveedor"].fillna("")
        nuevos = rot.loc[~rot["SKU"].isin(base["SKU"]), ["SKU", "Producto ML"]].rename(columns={"Producto ML": "Descripción"})
        if len(nuevos):
            base = pd.concat([base, nuevos.assign(Costo=None, Proveedor="", Discontinuado=False,
                                                  **{"Múltiplo de compra": 1})], ignore_index=True)
        base["Discontinuado"] = base["Discontinuado"].fillna(False).astype(bool)
        base["Foto"] = base["SKU"].map(rot.set_index("SKU")["Foto"]) if "Foto" in rot else None
        base["SKU ML"] = base["SKU"].map(rot.set_index("SKU")["SKU ML"]).fillna("")
        base["Ver foto"] = base["Foto"].map(foto_grande)
        f1, f2 = st.columns(2)
        solo_faltantes = f1.toggle(
            "Solo los que falta completar",
            help="Muestra solo los productos activos a los que les falta el costo o el proveedor.")
        ocultar_disc = f2.toggle(
            "Ocultar discontinuados", value=False,
            help="Esconde de esta lista los productos marcados como discontinuados (no se borran).")
        mostrar = base
        if solo_faltantes:
            mostrar = mostrar[(mostrar["Costo"].isna() | (mostrar["Proveedor"] == "")) & ~mostrar["Discontinuado"]]
        if ocultar_disc:
            mostrar = mostrar[~mostrar["Discontinuado"]]
        ed_prod = st.data_editor(
            mostrar[["Foto", "Ver foto", "SKU ML", "Descripción", "Costo", "Proveedor", "Múltiplo de compra", "Discontinuado", "SKU"]],
            key="ed_prod", hide_index=True, width="stretch", height=520, row_height=48,
            disabled=["Foto", "Ver foto", "SKU ML", "SKU"],
            column_config={
            "Foto": st.column_config.ImageColumn("Foto", width="small",
                                                 help="Foto de la publicación en Mercado Libre. Pasá el mouse "
                                                      "(o tocá) la foto para verla más grande."),
            "Ver foto": st.column_config.LinkColumn(
                "Ampliar", display_text="🔍 Ver", width="small",
                help="Abre la foto en tamaño grande, en otra pestaña."),
                "SKU ML": st.column_config.LinkColumn(
                    "SKU 🔗", display_text=r"#sku=(.*)$",
                    help="Código del producto en Mercado Libre (el SKU de la publicación o de la variante de "
                         "color/talle). Tocalo para abrir la publicación en Mercado Libre. No se puede editar."),
                "SKU": None,
                "Descripción": st.column_config.TextColumn(
                    "Descripción ✏️", width="large",
                    help="Nombre para reconocer el producto en el dashboard, por ejemplo \"Vestido lino negro M\". "
                         "Viene del título de ML y lo podés acortar."),
                "Costo": st.column_config.NumberColumn(
                    "Costo ($) ✏️", format="localized", min_value=0,
                    help="Lo que te cuesta comprar UNA unidad de este producto (esta prenda, en este color y talle), "
                         "sin envío de ML. Se usa para calcular la ganancia y el dinero a disponer en las compras."),
                "Proveedor": st.column_config.SelectboxColumn(
                    "Proveedor ✏️", options=[""] + lista_proveedores,
                    help="A quién le comprás este producto. Elegilo de la lista; si no está, agregalo primero en "
                         "la tabla Proveedores de abajo y guardala."),
                "Múltiplo de compra": st.column_config.NumberColumn(
                    "Múltiplo ✏️", min_value=1, step=1,
                    help="Si el proveedor vende solo por pack o por curva de talles, poné cuántas unidades trae "
                         "(ej.: 3). La compra sugerida se redondea a ese número. Si se compra de a una, dejá 1."),
                "Discontinuado": st.column_config.CheckboxColumn(
                    "Discontinuado ✏️",
                    help="Tildalo si ya no vas a reponer este producto (fin de temporada, modelo que no se fabrica "
                         "más, etc.). Deja de aparecer en Compras sugeridas, pero sus ventas se siguen viendo."),
            })
        if st.button("💾 Guardar productos", type="primary",
                     help="Guarda en la planilla todos los cambios de la tabla de productos."):
            final = base.drop(columns=["Foto", "Ver foto", "SKU ML"]).set_index("SKU")
            final.update(ed_prod.drop(columns=["Foto", "Ver foto", "SKU ML"]).set_index("SKU"))
            final = final.reset_index()
            final["Discontinuado"] = final["Discontinuado"].astype(bool)
            try:
                guardar("guardarProductos", "productos", registros(final))
                st.success("Productos guardados")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo guardar: {e}")
    st.divider()
    with st.container():
        st.subheader("Proveedores")
        st.markdown('<p class="nota">Agregá un proveedor con el ➕ de abajo de la tabla. Para borrar uno, '
                    'seleccioná la fila y tocá el tacho.</p>', unsafe_allow_html=True)
        ed_prov = st.data_editor(
            proveedores, key="ed_prov", hide_index=True, width="stretch", num_rows="dynamic",
            column_config={
                "Proveedor": st.column_config.TextColumn(
                    "Proveedor ✏️", required=True,
                    help="Nombre del proveedor o taller, como querés verlo en la lista (ej.: \"Taller Flores\"). "
                         "No se puede repetir."),
                "Contacto": st.column_config.TextColumn(
                    "Contacto ✏️", help="Persona con la que hablás para hacer los pedidos."),
                "Teléfono": st.column_config.TextColumn(
                    "Teléfono ✏️", help="Teléfono o WhatsApp para hacer el pedido."),
                "Notas": st.column_config.TextColumn(
                    "Notas ✏️", width="large",
                    help="Datos útiles: días de entrega, pedido mínimo, forma de pago, si vende por curva, etc."),
            })
        if st.button("💾 Guardar proveedores", type="primary",
                     help="Guarda en la planilla la lista de proveedores."):
            final = ed_prov.fillna("")
            final = final[final["Proveedor"].str.strip() != ""]
            if final["Proveedor"].duplicated().any():
                st.error("Hay proveedores repetidos.")
            else:
                try:
                    guardar("guardarProveedores", "proveedores", registros(final))
                    st.success("Proveedores guardados")
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo guardar: {e}")

# ================================================================= CONFIGURACIÓN
with tab_cfg:
    st.subheader("Parámetros de compra")
    with st.form("cfg"):
        c1, c2 = st.columns(2)
        frec = c1.number_input(
            "¿Cada cuántos días hacés las compras?", 1, 120, int(cfg["frecuencia_compra_dias"]),
            help="Cada cuánto le hacés pedidos a los proveedores (ej.: 15 si comprás cada dos semanas). "
                 "La compra sugerida alcanza hasta la próxima compra.")
        dem = c2.number_input(
            "¿Cuántos días tarda en llegar la mercadería?", 0, 60, int(cfg["demora_entrega_dias"]),
            help="Días entre que hacés el pedido y la mercadería está lista para vender (incluí confección si "
                 "el taller la hace a pedido).")
        seg = c1.number_input(
            "Días de colchón (stock de seguridad)", 0, 60, int(cfg["stock_seguridad_dias"]),
            help="Días extra de stock por si un producto se vende más de lo normal o el proveedor se atrasa.")
        ven = c2.number_input(
            "Días de ventas para calcular la rotación", 14, 365, int(cfg["ventana_analisis_dias"]),
            help="Cuántos días de ventas se usan para sacar el promedio diario. 90 es un buen equilibrio. Menos días "
                 "reacciona más rápido a la temporada; más días es más estable.")
        if st.form_submit_button("💾 Guardar", type="primary"):
            nueva = {"frecuencia_compra_dias": frec, "demora_entrega_dias": dem,
                     "stock_seguridad_dias": seg, "ventana_analisis_dias": ven}
            try:
                if DEMO:
                    st.session_state.demo["config"] = nueva
                else:
                    guardar("guardarConfig", "config", nueva)
                st.success("Guardado")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo guardar: {e}")
    st.markdown(
        '<p class="nota">En indumentaria las ventas cambian con la temporada: al empezar una temporada nueva conviene '
        'bajar los días de rotación (por ejemplo a 30) para que la sugerencia siga más rápido lo que se está vendiendo.</p>',
        unsafe_allow_html=True)
