"""Datos de demostración (se usan cuando todavía no está conectada la planilla)."""
import base64

import numpy as np
import pandas as pd

TZ = "America/Argentina/Buenos_Aires"

PROVEEDORES = [
    {"Proveedor": "Taller Flores", "Contacto": "Marta", "Teléfono": "11 5555-0001", "Notas": "Confección propia, entrega en 10 días"},
    {"Proveedor": "Textil Once", "Contacto": "Diego", "Teléfono": "11 5555-0002", "Notas": "Vende por curva de talles"},
    {"Proveedor": "Mayorista Avellaneda", "Contacto": "Laura", "Teléfono": "11 5555-0003", "Notas": "Pedido mínimo 12 prendas"},
    {"Proveedor": "Importadora Moda", "Contacto": "Sofía", "Teléfono": "11 5555-0004", "Notas": "Paga contra entrega"},
]

CATALOGO = [
    # sku, producto, variante, proveedor, costo, precio, ventas/día, stock, múltiplo
    ("VES-LIN-NEG-M", "Vestido largo de lino", "Negro / M", "Taller Flores", 18500, 42900, 1.4, 6, 1),
    ("VES-LIN-NEG-L", "Vestido largo de lino", "Negro / L", "Taller Flores", 18500, 42900, 0.9, 0, 1),
    ("VES-LIN-BEI-M", "Vestido largo de lino", "Beige / M", "Taller Flores", 18500, 42900, 1.1, 3, 1),
    ("VES-COR-FLO-S", "Vestido corto floreado", "Floreado / S", "Textil Once", 12800, 29900, 1.6, 12, 3),
    ("VES-COR-FLO-M", "Vestido corto floreado", "Floreado / M", "Textil Once", 12800, 29900, 2.0, 4, 3),
    ("VES-COR-FLO-L", "Vestido corto floreado", "Floreado / L", "Textil Once", 12800, 29900, 0.8, 9, 3),
    ("VES-SAT-VER-U", "Vestido de fiesta satén", "Verde esmeralda / Único", "Importadora Moda", 31000, 69900, 0.45, 2, 1),
    ("VES-SAT-NEG-U", "Vestido de fiesta satén", "Negro / Único", "Importadora Moda", 31000, 69900, 0.6, 0, 1),
    ("VES-MID-ROJ-M", "Vestido midi wrap", "Rojo / M", "Taller Flores", 16900, 38900, 0.7, 5, 1),
    ("VES-MID-AZU-M", "Vestido midi wrap", "Azul / M", "Taller Flores", 16900, 38900, 0.35, 8, 1),
    ("CAM-OVE-BLA-U", "Camisa oversize de lino", "Blanco / Único", "Mayorista Avellaneda", 9800, 24900, 1.2, 14, 6),
    ("CAM-OVE-CEL-U", "Camisa oversize de lino", "Celeste / Único", "Mayorista Avellaneda", 9800, 24900, 0.5, 3, 6),
    ("TOP-BRA-NEG-S", "Top bralette", "Negro / S", "Textil Once", 5200, 13900, 1.8, 20, 3),
    ("TOP-BRA-NEG-M", "Top bralette", "Negro / M", "Textil Once", 5200, 13900, 1.3, 2, 3),
    ("POL-PLI-NEG-U", "Pollera plisada", "Negro / Único", "Mayorista Avellaneda", 8900, 21900, 0.9, 7, 6),
    ("PAN-PAL-BEI-M", "Pantalón palazzo", "Beige / M", "Mayorista Avellaneda", 11200, 27900, 0.6, 0, 6),
    ("PAN-PAL-NEG-M", "Pantalón palazzo", "Negro / M", "Mayorista Avellaneda", 11200, 27900, 1.0, 11, 6),
    ("CON-LIN-ARE-M", "Conjunto de lino", "Arena / M", "Importadora Moda", 22500, 52900, 0.4, 4, 1),
    ("KIM-EST-U", "Kimono estampado", "Único", "Importadora Moda", 10500, 26900, 0.25, 6, 1),
    ("SAC-TEJ-CRU-U", "Saco tejido", "Crudo / Único", "Textil Once", 14000, 34900, 0.0, 10, 3),
    ("BOD-MAN-NEG-S", "Body manga larga", "Negro / S", "Textil Once", 6100, 15900, 0.3, 0, 3),
    ("VES-CAM-JEA-M", "Vestido camisero de jean", "Jean / M", "Mayorista Avellaneda", 15500, 36900, 0.2, 3, 6),
]


COLORES = {"Negro": "#2B2B2B", "Beige": "#D8C3A5", "Floreado": "#E58FA8", "Verde": "#2E8B57", "Rojo": "#C0392B",
           "Azul": "#2F5D9E", "Blanco": "#F2F2F2", "Celeste": "#9CC9E8", "Arena": "#CDB891", "Crudo": "#EFE6D2",
           "Jean": "#4A6E9A"}


def foto_demo(variante):
    """Silueta de vestido del color de la variante (solo para el modo demostración)."""
    color = next((c for k, c in COLORES.items() if k in variante), "#B9A27A")
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' fill='#F7F3EC'/>"
           f"<path d='M38 12 L62 12 L58 30 L74 88 L26 88 L42 30 Z' fill='{color}' stroke='#8a7a5a' stroke-width='1.5'/>"
           f"<path d='M38 12 Q50 22 62 12' fill='none' stroke='#8a7a5a' stroke-width='1.5'/></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def datos_demo(dias=365, semilla=7):
    rng = np.random.default_rng(semilla)
    hoy = pd.Timestamp.now(tz=TZ).normalize()
    ventas, stock, productos = [], [], []
    orden = 2000010000000000
    for i, (sku, prod, var, prov, costo, precio, diaria, stk, mult) in enumerate(CATALOGO):
        pub = f"MLA{1400000000 + i * 137}"
        stock.append({"SKU": sku, "Producto": prod, "Variante": var, "Publicación": pub, "Variación": "",
                      "Estado": "Activa" if stk > 0 else "Pausada", "Stock": stk, "Precio": precio,
                      "Producto de usuario": "", "Foto": foto_demo(var)})
        productos.append({"SKU": sku, "Descripción": prod + (f" — {var}" if var else ""),
                          "Costo": costo if i % 9 != 8 else "",   # algunos sin costo, como pasa en la realidad
                          "Proveedor": prov if i % 11 != 10 else "", "Múltiplo de compra": mult,
                          "Discontinuado": sku == "BOD-MAN-NEG-S"})
        for d in range(dias):
            fecha = hoy - pd.Timedelta(days=d)
            estacional = 1.4 if fecha.month in (11, 12, 1) else (0.8 if fecha.month in (6, 7) else 1.0)
            finde = 1.4 if fecha.dayofweek >= 4 else 0.85
            n = rng.poisson(diaria * estacional * finde)
            for _ in range(n):
                orden += int(rng.integers(1, 50))
                cant = int(rng.choice([1, 1, 1, 1, 2]))
                hora = fecha + pd.Timedelta(minutes=int(rng.integers(8 * 60, 23 * 60)))
                p = precio * (0.88 if d > 180 else 1.0)  # precios más bajos hace 6 meses
                ventas.append({
                    "Fecha": hora.tz_convert("UTC").isoformat(), "Mes": hora.strftime("%Y-%m"),
                    "Orden": str(orden), "Estado": "Cancelada" if rng.random() < 0.04 else "Pagada",
                    "SKU": sku, "Producto": prod, "Variante": var, "Publicación": pub, "Variación": "",
                    "Cantidad": cant, "Precio unitario": p, "Subtotal": cant * p,
                    "Comisión ML": round(cant * p * 0.145, 2), "Comprador": f"COMPRADOR{int(rng.integers(1000, 9999))}",
                    "Pack": "",
                })
    return {
        "ventas": ventas, "stock": stock, "productos": productos,
        "proveedores": [dict(p) for p in PROVEEDORES],
        "config": {"frecuencia_compra_dias": 15, "demora_entrega_dias": 3,
                   "stock_seguridad_dias": 3, "ventana_analisis_dias": 90},
        "actualizado": "datos de ejemplo",
    }
