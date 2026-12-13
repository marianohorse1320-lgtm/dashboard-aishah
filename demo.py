"""Datos de demostración (se usan cuando todavía no está conectada la planilla)."""
import numpy as np
import pandas as pd

TZ = "America/Argentina/Buenos_Aires"

PROVEEDORES = [
    {"Proveedor": "Distribuidora Norte", "Contacto": "Carlos", "Teléfono": "11 5555-0001", "Notas": "Entrega martes y viernes"},
    {"Proveedor": "Bodega del Valle", "Contacto": "Laura", "Teléfono": "11 5555-0002", "Notas": "Pedido mínimo 10 cajas"},
    {"Proveedor": "Cervecería Sur", "Contacto": "Martín", "Teléfono": "11 5555-0003", "Notas": ""},
    {"Proveedor": "Importadora Andes", "Contacto": "Sofía", "Teléfono": "11 5555-0004", "Notas": "Paga contra entrega"},
]

CATALOGO = [
    # sku, producto, variante, proveedor, costo, precio, ventas/día, stock, múltiplo
    ("FER-750", "Fernet Branca 750 ml", "", "Distribuidora Norte", 9800, 14500, 3.2, 18, 6),
    ("FER-1L", "Fernet Branca 1 L", "", "Distribuidora Norte", 12500, 18200, 2.1, 4, 6),
    ("COC-225", "Coca-Cola 2,25 L", "Pack x 6", "Distribuidora Norte", 11000, 16900, 2.8, 30, 1),
    ("SPR-225", "Sprite 2,25 L", "Pack x 6", "Distribuidora Norte", 10200, 15500, 0.9, 12, 1),
    ("APE-750", "Aperol 750 ml", "", "Importadora Andes", 7900, 11900, 1.6, 0, 6),
    ("CAM-750", "Campari 750 ml", "", "Importadora Andes", 8200, 12400, 0.7, 9, 6),
    ("GIN-BEE", "Gin Beefeater 700 ml", "", "Importadora Andes", 21000, 31500, 0.6, 5, 6),
    ("GIN-BOM", "Gin Bombay Sapphire 750 ml", "", "Importadora Andes", 27500, 39900, 0.4, 7, 6),
    ("WHI-JW", "Whisky Johnnie Walker Red 1 L", "", "Importadora Andes", 24000, 35800, 0.5, 2, 6),
    ("MAL-TRA", "Malbec Trapiche Roble", "Caja x 6", "Bodega del Valle", 26000, 38500, 0.8, 6, 1),
    ("MAL-LUI", "Luigi Bosca Malbec", "Caja x 6", "Bodega del Valle", 54000, 79900, 0.3, 4, 1),
    ("CAB-NIE", "Nieto Senetiner Cabernet", "Caja x 6", "Bodega del Valle", 33000, 48900, 0.35, 0, 1),
    ("ESP-CHA", "Espumante Chandon Brut", "", "Bodega del Valle", 11500, 17200, 1.1, 14, 6),
    ("ESP-BAR", "Baron B Extra Brut", "", "Bodega del Valle", 19800, 29500, 0.25, 8, 6),
    ("CER-PAT-L", "Cerveza Patagonia Amber Lager", "Lata 473 ml x 24", "Cervecería Sur", 38000, 54900, 0.9, 3, 1),
    ("CER-PAT-W", "Cerveza Patagonia Weisse", "Lata 473 ml x 24", "Cervecería Sur", 38000, 54900, 0.45, 6, 1),
    ("CER-STE", "Cerveza Stella Artois", "Lata 473 ml x 24", "Cervecería Sur", 29500, 42900, 1.4, 10, 1),
    ("CER-COR", "Cerveza Corona 710 ml", "Pack x 12", "Cervecería Sur", 27000, 39500, 1.2, 1, 1),
    ("ENE-RED", "Red Bull 250 ml", "Pack x 24", "Distribuidora Norte", 36000, 52900, 0.55, 9, 1),
    ("AGU-VIL", "Agua Villavicencio 2 L", "Pack x 6", "Distribuidora Norte", 5200, 8900, 0.0, 15, 1),
    ("VOD-ABS", "Vodka Absolut 750 ml", "", "Importadora Andes", 17500, 26500, 0.3, 11, 6),
    ("TER-GOL", "Tereré Gold Pomelo 1,5 L", "Pack x 6", "Distribuidora Norte", 7400, 11900, 0.2, 0, 1),
]


def datos_demo(dias=365, semilla=7):
    rng = np.random.default_rng(semilla)
    hoy = pd.Timestamp.now(tz=TZ).normalize()
    ventas, stock, productos = [], [], []
    orden = 2000010000000000
    for i, (sku, prod, var, prov, costo, precio, diaria, stk, mult) in enumerate(CATALOGO):
        pub = f"MLA{1400000000 + i * 137}"
        stock.append({"SKU": sku, "Producto": prod, "Variante": var, "Publicación": pub, "Variación": "",
                      "Estado": "Activa" if stk > 0 else "Pausada", "Stock": stk, "Precio": precio,
                      "Producto de usuario": ""})
        productos.append({"SKU": sku, "Descripción": prod + (f" — {var}" if var else ""),
                          "Costo": costo if i % 9 != 8 else "",   # algunos sin costo, como pasa en la realidad
                          "Proveedor": prov if i % 11 != 10 else "", "Múltiplo de compra": mult})
        for d in range(dias):
            fecha = hoy - pd.Timedelta(days=d)
            estacional = 1.35 if fecha.month in (12, 1, 2) else 1.0
            finde = 1.4 if fecha.dayofweek >= 4 else 0.85
            n = rng.poisson(diaria * estacional * finde)
            for _ in range(n):
                orden += int(rng.integers(1, 50))
                cant = int(rng.choice([1, 1, 1, 2, 3]))
                hora = fecha + pd.Timedelta(minutes=int(rng.integers(8 * 60, 23 * 60)))
                p = precio * (0.88 if d > 180 else 1.0)  # precios más bajos hace 6 meses
                ventas.append({
                    "Fecha": hora.tz_convert("UTC").isoformat(), "Mes": hora.strftime("%Y-%m"),
                    "Orden": str(orden), "Estado": "Cancelada" if rng.random() < 0.04 else "Pagada",
                    "SKU": sku, "Producto": prod, "Variante": var, "Publicación": pub, "Variación": "",
                    "Cantidad": cant, "Precio unitario": p, "Subtotal": cant * p,
                    "Comisión ML": round(cant * p * 0.135, 2), "Comprador": f"COMPRADOR{int(rng.integers(1000, 9999))}",
                    "Pack": "",
                })
    return {
        "ventas": ventas, "stock": stock, "productos": productos,
        "proveedores": [dict(p) for p in PROVEEDORES],
        "config": {"frecuencia_compra_dias": 15, "demora_entrega_dias": 3,
                   "stock_seguridad_dias": 3, "ventana_analisis_dias": 90},
        "actualizado": "datos de ejemplo",
    }
