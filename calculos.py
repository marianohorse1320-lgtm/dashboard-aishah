import re
"""Cálculos del dashboard: limpieza de datos, rotación por SKU y compras sugeridas."""
import math

import numpy as np
import pandas as pd

TZ = "America/Argentina/Buenos_Aires"

COLS_VENTAS = ["Fecha", "Mes", "Orden", "Estado", "SKU", "Producto", "Variante", "Publicación",
               "Variación", "Cantidad", "Precio unitario", "Subtotal", "Comisión ML", "Comprador", "Pack"]
COLS_STOCK = ["SKU", "Producto", "Variante", "Publicación", "Variación", "Estado", "Stock", "Precio",
              "Producto de usuario", "Foto", "Link"]
COLS_PRODUCTOS = ["SKU", "Descripción", "Costo", "Proveedor", "Múltiplo de compra", "Discontinuado"]
COLS_PROVEEDORES = ["Proveedor", "Contacto", "Teléfono", "Notas"]

CONFIG_DEFECTO = {
    "frecuencia_compra_dias": 15,
    "demora_entrega_dias": 3,
    "stock_seguridad_dias": 3,
    "ventana_analisis_dias": 90,
}

ESTADOS = ["🔴 Sin stock", "🟠 Urgente", "🟡 Comprar", "🟢 OK", "⚪ Sin ventas", "⛔ Discontinuado", "⚫ Sin publicación"]


def foto_grande(url):
    """Link a la foto en tamaño original de Mercado Libre (se abre en otra pestaña)."""
    if not isinstance(url, str) or not url.startswith("http"):
        return None
    return re.sub(r"-[A-Z]\.(jpg|jpeg|png|webp)$", r"-O.\1", url)


def link_ml(publicacion):
    """Link a la publicación de Mercado Libre a partir del ID (ej.: MLA123 → .../MLA-123)."""
    p = str(publicacion or "").strip()
    if len(p) > 3 and p[:3].isalpha() and p[3:].isdigit():
        return f"https://articulo.mercadolibre.com.ar/{p[:3]}-{p[3:]}"
    return ""


def pesos(x, decimales=0):
    """Formato argentino: $ 1.234.567"""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    s = f"{x:,.{decimales}f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"$ {s}"


def _texto(serie):
    s = serie.astype(str).str.strip()
    s = s.replace({"nan": "", "None": "", "NaT": ""})
    return s.str.replace(r"\.0$", "", regex=True)


def _numero(serie, defecto=0.0):
    return pd.to_numeric(serie, errors="coerce").fillna(defecto)


def tabla(filas, columnas):
    df = pd.DataFrame(filas or [])
    for c in columnas:
        if c not in df.columns:
            df[c] = None
    return df[columnas].copy()


def preparar(datos):
    """Convierte la respuesta de Google Sheets en DataFrames limpios."""
    ventas = tabla(datos.get("ventas"), COLS_VENTAS)
    stock = tabla(datos.get("stock"), COLS_STOCK)
    productos = tabla(datos.get("productos"), COLS_PRODUCTOS)
    proveedores = tabla(datos.get("proveedores"), COLS_PROVEEDORES)

    for c in ["Mes", "Orden", "Estado", "SKU", "Producto", "Variante", "Publicación", "Variación", "Comprador", "Pack"]:
        ventas[c] = _texto(ventas[c])
    for c in ["Cantidad", "Precio unitario", "Subtotal", "Comisión ML"]:
        ventas[c] = _numero(ventas[c])
    ventas["Fecha"] = pd.to_datetime(ventas["Fecha"], utc=True, errors="coerce").dt.tz_convert(TZ)
    ventas = ventas.dropna(subset=["Fecha"])

    for c in ["SKU", "Producto", "Variante", "Publicación", "Variación", "Estado", "Producto de usuario", "Foto", "Link"]:
        stock[c] = _texto(stock[c])
    stock["Stock"] = _numero(stock["Stock"])
    stock["Precio"] = _numero(stock["Precio"])

    # Si una publicación tiene SKU hoy, las ventas viejas de esa publicación se asignan a ese SKU
    clave_stock = stock["Publicación"] + "|" + stock["Variación"]
    mapa = dict(zip(clave_stock, stock["SKU"]))
    clave_ventas = ventas["Publicación"] + "|" + ventas["Variación"]
    ventas["SKU"] = clave_ventas.map(mapa).fillna(ventas["SKU"])

    productos["SKU"] = _texto(productos["SKU"])
    productos["Descripción"] = _texto(productos["Descripción"])
    productos["Proveedor"] = _texto(productos["Proveedor"])
    productos["Costo"] = pd.to_numeric(productos["Costo"], errors="coerce")
    productos["Múltiplo de compra"] = _numero(productos["Múltiplo de compra"], 1).clip(lower=1).astype(int)
    productos["Discontinuado"] = productos["Discontinuado"].map(
        lambda x: str(x).strip().lower() in ("true", "verdadero", "1", "si", "sí", "x")).astype(bool)
    productos = productos[productos["SKU"] != ""].drop_duplicates("SKU", keep="first")

    for c in COLS_PROVEEDORES:
        proveedores[c] = _texto(proveedores[c])
    proveedores = proveedores[proveedores["Proveedor"] != ""]

    cfg = dict(CONFIG_DEFECTO)
    for k, v in (datos.get("config") or {}).items():
        try:
            cfg[k] = int(float(v))
        except (TypeError, ValueError):
            pass
    return ventas, stock, productos, proveedores, cfg


def stock_por_sku(stock):
    if stock.empty:
        return pd.DataFrame(columns=["Stock", "Precio publicado", "Producto ML", "Publicaciones", "Foto", "Link"])
    s = stock.copy()
    # Publicaciones que comparten stock (mismo "producto de usuario") se cuentan una sola vez
    s["_unico"] = np.where(s["Producto de usuario"] != "", s["Producto de usuario"],
                           s["Publicación"] + "|" + s["Variación"])
    s = s.drop_duplicates(["SKU", "_unico"])
    s["Producto ML"] = s["Producto"] + s["Variante"].map(lambda x: f" — {x}" if x else "")
    s["Link"] = [l if l else link_ml(p) for l, p in zip(s["Link"], s["Publicación"])]
    return s.groupby("SKU").agg(**{
        "Stock": ("Stock", "sum"),
        "Precio publicado": ("Precio", "max"),
        "Producto ML": ("Producto ML", "first"),
        "Publicaciones": ("Publicación", "nunique"),
        "Foto": ("Foto", lambda f: next((x for x in f if x), None)),
        "Link": ("Link", lambda f: next((x for x in f if x), "")),
    })


def calcular_rotacion(ventas, stock, productos, cfg, hoy=None):
    """Una fila por SKU con rotación, días de stock, estado y compra sugerida."""
    hoy = hoy or pd.Timestamp.now(tz=TZ)
    ventana = max(int(cfg["ventana_analisis_dias"]), 7)
    frecuencia = int(cfg["frecuencia_compra_dias"])
    demora = int(cfg["demora_entrega_dias"])
    seguridad = int(cfg["stock_seguridad_dias"])
    cobertura = frecuencia + demora + seguridad

    pagadas = ventas[ventas["Estado"] == "Pagada"]
    stk = stock_por_sku(stock)
    primera_venta = pagadas.groupby("SKU")["Fecha"].min()
    ultima_venta = pagadas.groupby("SKU")["Fecha"].max()

    # Fin de la ventana de análisis por SKU: hoy, o la ÚLTIMA VENTA si el producto está sin stock.
    # Así los días sin stock (en los que no se podía vender) no bajan la venta diaria.
    stock_sku = stk["Stock"] if len(stk) else pd.Series(dtype=float)
    sin_stock = ultima_venta.index.to_series().map(lambda s: stock_sku.get(s, 0) <= 0).astype(bool)
    fin = ultima_venta.where(sin_stock, hoy)
    p = pagadas.assign(_fin=pagadas["SKU"].map(fin))
    recientes = p[(p["Fecha"] <= p["_fin"]) & (p["Fecha"] > p["_fin"] - pd.Timedelta(days=ventana))]

    vend = recientes.groupby("SKU").agg(**{
        "Vendidas": ("Cantidad", "sum"),
        "Facturación": ("Subtotal", "sum"),
        "Comisión": ("Comisión ML", "sum"),
    })
    pub_venta = pagadas.sort_values("Fecha").groupby("SKU")["Publicación"].last()
    nombre_venta = (recientes.assign(_n=recientes["Producto"] + recientes["Variante"].map(lambda x: f" — {x}" if x else ""))
                    .groupby("SKU")["_n"].first())
    skus = sorted(set(stk.index) | set(vend.index))
    df = pd.DataFrame(index=pd.Index(skus, name="SKU"))
    df = df.join(stk).join(vend)
    df["Producto ML"] = df["Producto ML"].fillna(nombre_venta)
    df["Link"] = df["Link"].where(df["Link"].fillna("") != "", pub_venta.reindex(df.index).map(link_ml))
    # Link que muestra el SKU como texto (la tabla lo lee con display_text)
    df["SKU ML"] = [f"{l}#sku={s}" if l else "" for l, s in zip(df["Link"].fillna(""), df.index)]
    df["Ver foto"] = df["Foto"].map(foto_grande)
    df = df.join(productos.set_index("SKU")[["Descripción", "Costo", "Proveedor", "Múltiplo de compra", "Discontinuado"]])

    df["Producto"] = df["Descripción"].where(df["Descripción"].fillna("") != "", df["Producto ML"]).fillna("")
    df["Proveedor"] = df["Proveedor"].fillna("")
    df["Múltiplo de compra"] = df["Múltiplo de compra"].fillna(1).astype(int)
    df["Discontinuado"] = df["Discontinuado"].fillna(False).astype(bool)
    df["Stock"] = df["Stock"].fillna(0)
    for c in ["Vendidas", "Facturación", "Comisión"]:
        df[c] = df[c].fillna(0)

    # Días que se usan para el promedio: la ventana (que termina hoy, o en la última venta si
    # está sin stock), o menos si el producto es nuevo
    fin_sku = fin.reindex(df.index)
    dias_desde_primera = (fin_sku - primera_venta.reindex(df.index)).dt.days + 1
    df["Última venta"] = ultima_venta.reindex(df.index).dt.tz_localize(None)
    df["Días analizados"] = dias_desde_primera.clip(lower=7, upper=ventana).fillna(ventana).astype(int)
    df["Venta diaria"] = df["Vendidas"] / df["Días analizados"]

    with np.errstate(divide="ignore", invalid="ignore"):
        df["Días de stock"] = np.where(df["Venta diaria"] > 0, df["Stock"] / df["Venta diaria"], np.inf)

    necesidad = df["Venta diaria"] * cobertura - df["Stock"]
    sugerido = np.ceil(necesidad.clip(lower=0) - 1e-9).clip(lower=0)
    mult = df["Múltiplo de compra"].clip(lower=1)
    df["Sugerido"] = (np.ceil(sugerido / mult) * mult).astype(int)
    # Productos que se vendieron pero ya no tienen publicación activa ni pausada: no se sugieren
    publicado = df.index.isin(stk.index) if len(stk) else np.ones(len(df), dtype=bool)
    df.loc[~publicado, "Sugerido"] = 0
    # Productos marcados como discontinuados: no se vuelven a comprar
    df.loc[df["Discontinuado"], "Sugerido"] = 0
    df["Inversión"] = df["Sugerido"] * df["Costo"]

    df["_publicado"] = publicado

    def estado(r):
        if r["Discontinuado"]:
            return "⛔ Discontinuado"
        if not r["_publicado"]:
            return "⚫ Sin publicación"
        if r["Venta diaria"] <= 0:
            return "⚪ Sin ventas"
        if r["Stock"] <= 0:
            return "🔴 Sin stock"
        if r["Días de stock"] < demora + seguridad:
            return "🟠 Urgente"
        if r["Sugerido"] > 0:
            return "🟡 Comprar"
        return "🟢 OK"
    df["Estado"] = df.apply(estado, axis=1) if len(df) else []

    # Clasificación ABC por unidades vendidas
    orden = df["Vendidas"].sort_values(ascending=False)
    total = orden.sum()
    acumulado = orden.cumsum() / total if total else orden * 0
    clase = pd.Series("Sin ventas", index=orden.index)
    clase[(orden > 0)] = "Baja"
    clase[(orden > 0) & (acumulado.shift(fill_value=0) < 0.95)] = "Media"
    clase[(orden > 0) & (acumulado.shift(fill_value=0) < 0.80)] = "Alta"
    df["Rotación"] = clase.reindex(df.index)

    # Rentabilidad por unidad (con lo vendido en la ventana)
    with np.errstate(divide="ignore", invalid="ignore"):
        df["Precio prom. venta"] = np.where(df["Vendidas"] > 0, df["Facturación"] / df["Vendidas"], df["Precio publicado"])
        com_unit = np.where(df["Vendidas"] > 0, df["Comisión"] / df["Vendidas"], np.nan)
    df["Ganancia unitaria"] = df["Precio prom. venta"] - np.nan_to_num(com_unit) - df["Costo"]
    df["Margen %"] = df["Ganancia unitaria"] / df["Precio prom. venta"]

    df["_orden"] = df["Estado"].map({e: i for i, e in enumerate(ESTADOS)})
    df = df.sort_values(["_orden", "Venta diaria"], ascending=[True, False]).drop(columns=["_orden", "_publicado"])
    return df.reset_index()


def ventas_mensuales(ventas, productos):
    pag = ventas[ventas["Estado"] == "Pagada"].copy()
    if pag.empty:
        return pd.DataFrame(columns=["Mes", "Órdenes", "Unidades", "Facturación", "Comisión ML", "Costo", "Ganancia"])
    costo = productos.set_index("SKU")["Costo"]
    pag["Costo"] = pag["Cantidad"] * pag["SKU"].map(costo)
    # La ganancia se calcula solo con las ventas de productos que tienen costo cargado
    pag["Ganancia"] = pag["Subtotal"] - pag["Comisión ML"] - pag["Costo"]
    g = pag.groupby("Mes").agg(**{
        "Órdenes": ("Orden", "nunique"),
        "Unidades": ("Cantidad", "sum"),
        "Facturación": ("Subtotal", "sum"),
        "Comisión ML": ("Comisión ML", "sum"),
        "Costo": ("Costo", lambda s: s.sum(min_count=1)),
        "Ganancia": ("Ganancia", lambda s: s.sum(min_count=1)),
    }).reset_index().sort_values("Mes")
    return g


def ventas_diarias(ventas, dias=60, hoy=None):
    hoy = (hoy or pd.Timestamp.now(tz=TZ)).normalize()
    pag = ventas[(ventas["Estado"] == "Pagada") & (ventas["Fecha"] >= hoy - pd.Timedelta(days=dias - 1))]
    serie = pag.groupby(pag["Fecha"].dt.normalize())["Subtotal"].sum()
    idx = pd.date_range(hoy - pd.Timedelta(days=dias - 1), hoy, freq="D")
    return serie.reindex(idx, fill_value=0).rename_axis("Día").reset_index(name="Facturación")
