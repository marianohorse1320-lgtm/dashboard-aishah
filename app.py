"""Dashboard de ventas, stock y compras — Mercado Libre (Aisha)."""
import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

from calculos import (ESTADOS, TZ, calcular_rotacion, pesos, preparar, ventas_diarias, ventas_mensuales)
from demo import datos_demo

ASSETS = Path(__file__).parent / "assets"
LOGO = ASSETS / "logo_aishah.png"
ICONO = ASSETS / "icono_aishah.png"

st.set_page_config(page_title="Aishah · Ventas y compras", page_icon=str(ICONO) if ICONO.exists() else "📦",
                   layout="wide")
if LOGO.exists():
    st.logo(str(LOGO), size="large", icon_image=str(ICONO))

AMARILLO = "#BE9637"   # dorado Aishah
AZUL = "#2F2A24"       # carbón
GRIS = "#8A8FA3"

st.markdown(f"""
<style>
  .block-container {{padding-top: 1.6rem; padding-bottom: 2rem;}}
  h1, h2, h3 {{color: {AZUL};}}
  div[data-testid="stMetric"] {{background: #FFFFFF; border: 1px solid #E8E9EF; border-radius: 12px; padding: 14px 16px;}}
  div[data-testid="stMetricLabel"] p {{color: {GRIS}; font-size: 0.85rem;}}
  .franja {{height: 6px; background: {AMARILLO}; border-radius: 3px; margin: -0.4rem 0 1.2rem 0; width: 90px;}}
  .nota {{color: {GRIS}; font-size: 0.85rem;}}
</style>
""", unsafe_allow_html=True)


def secreto(nombre, defecto=None):
    try:
        return st.secrets[nombre]
    except Exception:
        return defecto


URL = secreto("APPS_SCRIPT_URL")
API_KEY = secreto("API_KEY")
PASSWORD = secreto("DASHBOARD_PASSWORD")
DEMO = not URL

# ----------------------------------------------------------------- acceso
if PASSWORD and not st.session_state.get("autenticado"):
    if LOGO.exists():
        st.image(str(LOGO), width=160)
    st.title("Ventas y compras")
    with st.form("login"):
        clave = st.text_input("Contraseña", type="password")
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
                     help="Pide a la planilla que consulte Mercado Libre ahora (tarda hasta un par de minutos)."):
            with st.spinner("Consultando Mercado Libre…"):
                try:
                    llamar("sincronizar")
                    cargar_remoto.clear()
                    st.success("Listo")
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(str(e))
    st.divider()
    filtro_prov = st.multiselect("Proveedor", ["(sin proveedor)"] + lista_proveedores, placeholder="Todos")
    busqueda = st.text_input("Buscar producto o SKU", placeholder="Ej: fernet")
    st.divider()
    st.caption(
        f"Compra cada **{cfg['frecuencia_compra_dias']} días** · demora **{cfg['demora_entrega_dias']}** · "
        f"colchón **{cfg['stock_seguridad_dias']}** · rotación con los últimos **{cfg['ventana_analisis_dias']} días**"
    )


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

cab_logo, cab_tit = st.columns([1, 12], vertical_alignment="center")
if ICONO.exists():
    cab_logo.image(str(ICONO), width=64)
cab_tit.title("Ventas, stock y compras")
st.markdown('<div class="franja"></div>', unsafe_allow_html=True)

tab_res, tab_rot, tab_com, tab_cos, tab_cfg = st.tabs(
    ["📊 Resumen", "🔄 Rotación por SKU", "🛒 Compras sugeridas", "💲 Costos y proveedores", "⚙️ Configuración"])

# ================================================================= RESUMEN
with tab_res:
    mens = ventas_mensuales(ventas, productos)
    mes_act = hoy.strftime("%Y-%m")
    mes_ant = (hoy.replace(day=1) - pd.Timedelta(days=1)).strftime("%Y-%m")
    fila = lambda m: mens[mens["Mes"] == m].iloc[0] if (mens["Mes"] == m).any() else None  # noqa: E731
    a, b = fila(mes_act), fila(mes_ant)

    # Comparación justa: este mes hasta hoy vs. el mes pasado hasta el mismo día
    pag = ventas[ventas["Estado"] == "Pagada"]
    ini_ant = hoy.replace(day=1) - pd.offsets.MonthBegin(1)
    mismo_dia_ant = pag[(pag["Fecha"] >= ini_ant) & (pag["Fecha"] < ini_ant + (hoy - hoy.replace(day=1)))]["Subtotal"].sum()
    fact_act = a["Facturación"] if a is not None else 0
    delta = f"{(fact_act / mismo_dia_ant - 1):+.0%} vs. mes pasado" if mismo_dia_ant else None

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Facturación del mes", pesos(fact_act), delta,
              help="La variación compara contra el mes pasado hasta el mismo día.")
    c2.metric("Unidades vendidas en el mes", f"{int(a['Unidades']) if a is not None else 0:,}".replace(",", "."))
    gan = a["Ganancia"] if a is not None else None
    c3.metric("Ganancia estimada del mes", pesos(gan) if gan is not None and pd.notna(gan) else "Faltan costos",
              help="Facturación − comisión de ML − costo de la mercadería, solo de los productos que tienen costo "
                   "cargado. No descuenta envíos ni impuestos.")
    riesgo = rot[rot["Estado"].isin(["🔴 Sin stock", "🟠 Urgente"])]
    c4.metric("Sin stock o por agotarse", len(riesgo), help="Productos que se venden y no llegan a la próxima compra")

    izq, der = st.columns([3, 2])
    with izq:
        st.subheader("Facturación por mes")
        ult = mens.tail(12)
        fig = go.Figure()
        fig.add_bar(x=ult["Mes"], y=ult["Facturación"], name="Facturación", marker_color=AZUL,
                    hovertemplate="%{x}<br>$ %{y:,.0f}<extra></extra>")
        if ult["Ganancia"].notna().any():
            fig.add_scatter(x=ult["Mes"], y=ult["Ganancia"], name="Ganancia estimada", mode="lines+markers",
                            line=dict(color=AMARILLO, width=3), hovertemplate="%{x}<br>$ %{y:,.0f}<extra></extra>")
        fig.update_layout(height=330, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=1.1),
                          yaxis_tickprefix="$ ", plot_bgcolor="white", separators=",.")
        fig.update_yaxes(gridcolor="#EEE")
        st.plotly_chart(fig, width="stretch")
    with der:
        st.subheader("Últimos 60 días")
        dia = ventas_diarias(ventas, 60, hoy)
        dia["Promedio 7 días"] = dia["Facturación"].rolling(7, min_periods=1).mean()
        fig2 = go.Figure()
        fig2.add_bar(x=dia["Día"], y=dia["Facturación"], marker_color="#E6DCC6", name="Por día",
                     hovertemplate="%{x|%d/%m}<br>$ %{y:,.0f}<extra></extra>")
        fig2.add_scatter(x=dia["Día"], y=dia["Promedio 7 días"], mode="lines", line=dict(color=AZUL, width=3),
                         name="Promedio 7 días", hovertemplate="%{x|%d/%m}<br>$ %{y:,.0f}<extra></extra>")
        fig2.update_layout(height=330, margin=dict(l=0, r=0, t=10, b=0), showlegend=False,
                           yaxis_tickprefix="$ ", plot_bgcolor="white", separators=",.")
        fig2.update_yaxes(gridcolor="#EEE")
        st.plotly_chart(fig2, width="stretch")

    izq, der = st.columns(2)
    with izq:
        st.subheader(f"Más vendidos (últimos {cfg['ventana_analisis_dias']} días)")
        top = rot_f[rot_f["Vendidas"] > 0].nlargest(10, "Facturación")[["Producto", "Vendidas", "Facturación"]]
        st.dataframe(top, hide_index=True, width="stretch", column_config={
            "Facturación": st.column_config.NumberColumn("Facturación ($)", format="localized"),
            "Vendidas": st.column_config.NumberColumn("Unidades"),
        })
    with der:
        st.subheader("Atención")
        if riesgo.empty:
            st.success("Ningún producto con venta está por quedarse sin stock.")
        else:
            st.dataframe(filtrar(riesgo)[["Estado", "Producto", "Stock", "Días de stock", "Sugerido"]],
                         hide_index=True, width="stretch", column_config={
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
    estados_sel = st.pills("Estado", ESTADOS, selection_mode="multi", default=ESTADOS)
    vista = rot_f[rot_f["Estado"].isin(estados_sel or ESTADOS)].copy()
    vista["Días de stock"] = vista["Días de stock"].replace(float("inf"), None)
    st.dataframe(
        vista[["Estado", "SKU", "Producto", "Proveedor", "Rotación", "Stock", "Vendidas", "Venta diaria",
               "Días de stock", "Última venta", "Precio prom. venta", "Costo", "Ganancia unitaria", "Margen %"]],
        hide_index=True, width="stretch", height=560,
        column_config={
            "Vendidas": st.column_config.NumberColumn(f"Vendidas ({cfg['ventana_analisis_dias']} d)"),
            "Venta diaria": st.column_config.NumberColumn(format="%.2f"),
            "Última venta": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Días de stock": st.column_config.ProgressColumn(
                format="%.0f días", min_value=0,
                max_value=max(60, int(cfg["frecuencia_compra_dias"]) * 3)),
            "Precio prom. venta": st.column_config.NumberColumn("Precio prom. ($)", format="localized"),
            "Costo": st.column_config.NumberColumn("Costo ($)", format="localized"),
            "Ganancia unitaria": st.column_config.NumberColumn("Ganancia x unidad ($)", format="localized", help="Precio − comisión ML − costo"),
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
        'de cada producto. Podés corregir las cantidades antes de descargar el pedido.</p>', unsafe_allow_html=True)

    comp = rot_f[rot_f["Sugerido"] > 0].copy()
    if comp.empty:
        st.success("Con el stock actual no hace falta comprar nada en esta vuelta. 🎉")
    else:
        sin_costo = comp["Costo"].isna().sum()
        sin_prov = (comp["Proveedor"] == "").sum()
        total = comp["Inversión"].sum()
        c1, c2, c3 = st.columns(3)
        c1.metric("Dinero a disponer", pesos(total))
        c2.metric("Productos a comprar", len(comp))
        c3.metric("Unidades", f"{int(comp['Sugerido'].sum()):,}".replace(",", "."))
        if sin_costo or sin_prov:
            st.warning(f"{sin_costo} producto(s) sin costo y {sin_prov} sin proveedor: el total no los incluye completos. "
                       "Cargalos en la pestaña **Costos y proveedores**.")

        por_prov = (comp.assign(Proveedor=comp["Proveedor"].replace("", "(sin proveedor)"))
                    .groupby("Proveedor")["Inversión"].sum().sort_values())
        fig3 = px.bar(por_prov, orientation="h", color_discrete_sequence=[AZUL])
        fig3.update_traces(hovertemplate="%{y}<br>$ %{x:,.0f}<extra></extra>", texttemplate="$ %{x:,.0f}",
                           textposition="outside")
        fig3.update_layout(height=60 + 45 * len(por_prov), margin=dict(l=0, r=40, t=10, b=0), showlegend=False,
                           xaxis_title=None, yaxis_title=None, plot_bgcolor="white", separators=",.",
                           xaxis_visible=False, xaxis_range=[0, por_prov.max() * 1.25])
        st.plotly_chart(fig3, width="stretch")

        pedidos = []
        comp["_prov"] = comp["Proveedor"].replace("", "(sin proveedor)")
        orden_prov = sorted(comp["_prov"].unique(),
                            key=lambda x: (x == "(sin proveedor)", -comp.loc[comp["_prov"] == x, "Inversión"].sum()))
        for prov in orden_prov:
            grupo = comp[comp["_prov"] == prov]
            with st.expander(f"**{prov}** — {pesos(grupo['Inversión'].sum())} · {len(grupo)} productos",
                             expanded=len(comp) < 30):
                editado = st.data_editor(
                    grupo[["Estado", "SKU", "Producto", "Stock", "Venta diaria", "Días de stock", "Última venta", "Sugerido", "Costo"]]
                    .assign(**{"Días de stock": grupo["Días de stock"].replace(float("inf"), None)}),
                    key=f"pedido_{prov}", hide_index=True, width="stretch",
                    disabled=["Estado", "SKU", "Producto", "Stock", "Venta diaria", "Días de stock", "Última venta", "Costo"],
                    column_config={
                        "Producto": st.column_config.TextColumn(width="large"),
                        "Venta diaria": st.column_config.NumberColumn(format="%.2f"),
                        "Días de stock": st.column_config.NumberColumn(format="%.0f"),
                        "Última venta": st.column_config.DateColumn(format="DD/MM/YYYY"),
                        "Sugerido": st.column_config.NumberColumn("Comprar", min_value=0, step=1),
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
        st.markdown('<p class="nota">Cargá el costo de compra por unidad (tal como lo vendés en ML) y el proveedor. '
                    '"Múltiplo de compra" sirve si el proveedor vende por caja (ej.: 6).</p>', unsafe_allow_html=True)
        base = productos.copy()
        base["Proveedor"] = base["Proveedor"].fillna("")
        nuevos = rot.loc[~rot["SKU"].isin(base["SKU"]), ["SKU", "Producto ML"]].rename(columns={"Producto ML": "Descripción"})
        if len(nuevos):
            base = pd.concat([base, nuevos.assign(Costo=None, Proveedor="", **{"Múltiplo de compra": 1})], ignore_index=True)
        solo_faltantes = st.toggle("Mostrar solo los que no tienen costo o proveedor")
        if solo_faltantes:
            mostrar = base[base["Costo"].isna() | (base["Proveedor"] == "")]
        else:
            mostrar = base
        ed_prod = st.data_editor(
            mostrar, key="ed_prod", hide_index=True, width="stretch", height=520,
            disabled=["SKU"],
            column_config={
                "Descripción": st.column_config.TextColumn(width="large"),
                "Costo": st.column_config.NumberColumn("Costo ($)", format="localized", min_value=0),
                "Proveedor": st.column_config.SelectboxColumn(options=[""] + lista_proveedores),
                "Múltiplo de compra": st.column_config.NumberColumn(min_value=1, step=1),
            })
        if st.button("💾 Guardar productos", type="primary"):
            final = base.set_index("SKU")
            final.update(ed_prod.set_index("SKU"))
            final = final.reset_index()
            try:
                guardar("guardarProductos", "productos", registros(final))
                st.success("Productos guardados")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo guardar: {e}")
    st.divider()
    with st.container():
        st.subheader("Proveedores")
        st.markdown('<p class="nota">Agregá filas con el ➕ de abajo de la tabla.</p>', unsafe_allow_html=True)
        ed_prov = st.data_editor(proveedores, key="ed_prov", hide_index=True, width="stretch",
                                 num_rows="dynamic")
        if st.button("💾 Guardar proveedores", type="primary"):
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
        frec = c1.number_input("¿Cada cuántos días hacés las compras?", 1, 120, int(cfg["frecuencia_compra_dias"]))
        dem = c2.number_input("¿Cuántos días tarda en llegar la mercadería?", 0, 60, int(cfg["demora_entrega_dias"]))
        seg = c1.number_input("Días de colchón (stock de seguridad)", 0, 60, int(cfg["stock_seguridad_dias"]),
                              help="Stock extra por si un producto se vende más de lo normal.")
        ven = c2.number_input("Días de ventas para calcular la rotación", 14, 365, int(cfg["ventana_analisis_dias"]),
                              help="90 días es un buen equilibrio. Menos días reacciona más rápido a cambios; "
                                   "más días es más estable.")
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
        '<p class="nota">Tené en cuenta: si un producto estuvo sin stock varios días, vendió menos de lo que podría '
        'y la venta diaria sale más baja. Para esos casos conviene redondear la compra para arriba.</p>',
        unsafe_allow_html=True)
