# Aishah · Dashboard de ventas, stock y compras (Mercado Libre)

Se arma una sola vez. Después funciona solo: todos los días a las 7 la planilla trae de Mercado Libre las ventas y el stock, y el dashboard calcula la rotación y la compra sugerida.

```
Mercado Libre  ──►  Google Sheets (script)  ──►  Dashboard Streamlit (link)
                    ventas, stock, costos,       resumen, rotación, compras,
                    proveedores, configuración   edición de costos y proveedores
```

No usa IA y todo es gratis.

---

## Pasos 1 a 3 · Planilla, script y app de Mercado Libre (ya hechos)

- **Planilla:** "ML Aixa - Base del dashboard" (cuenta marianohorse1320@gmail.com).
- **Script:** "ML Aixa - Sincronizacion" en script.google.com, publicado como aplicación web. El código está en `google-sheets/Codigo.gs`.
- **App de Mercado Libre:** "Reportes Compras Aixa", creada con la cuenta de Aixa. Está en revisión.

Cuando Mercado Libre apruebe la app:
1. En el script, completá `CLIENT_ID` y `CLIENT_SECRET` (y `REDIRECT_URI` con la URL `/exec`) dentro de `configurar()`.
2. Ejecutá `configurar()` y abrí el link que aparece en el registro de ejecución con la cuenta de Aixa.
3. Ejecutá `sincronizarTodo()` y después `activarActualizacionDiaria()`.
4. La clave del dashboard (API_KEY) también aparece en el registro de ejecución de `configurar()`.

## Paso 4 · Subir el dashboard a GitHub

1. Creá una cuenta gratis en **github.com**.
2. Creá un repositorio **privado** (por ejemplo `ml-dashboard`).
3. Usá **Add file › Upload files** y subí: `app.py`, `calculos.py`, `demo.py`, `requirements.txt`, la carpeta `assets` (logo de Aishah) y la carpeta `.streamlit` (con `config.toml`).
   **No subas** el archivo `secrets.toml.ejemplo` con datos reales.

## Paso 5 · Publicarlo en Streamlit

1. Entrá a **share.streamlit.io** con tu cuenta de GitHub.
2. Tocá **Create app**, elegí el repositorio y como archivo principal poné `app.py`.
3. En **Advanced settings › Secrets**, pegá esto con tus datos:

   ```toml
   APPS_SCRIPT_URL = "https://script.google.com/macros/s/....../exec"
   API_KEY = "la clave del menú 4) de la planilla"
   DASHBOARD_PASSWORD = "una contraseña para Aisha"
   ```
4. Tocá **Deploy**. Te da un link (`https://algo.streamlit.app`) que Aisha puede abrir desde la PC o el celular.

> Si nadie entra durante 12 horas, Streamlit pone la app "a dormir". Al abrirla aparece un botón para despertarla y tarda unos 30 segundos. Los datos no se pierden porque están en la planilla.

---

## Cómo se calcula la compra

| Concepto | Cálculo |
|---|---|
| Venta diaria | Unidades pagadas en los últimos 90 días ÷ días analizados. Si el producto está sin stock, los 90 días se cuentan hacia atrás desde su última venta (los días sin stock no bajan el promedio). Si es nuevo, solo desde su primera venta |
| Días de stock | Stock en ML ÷ venta diaria |
| Cobertura | Días hasta la próxima compra + días de demora + días de colchón |
| **Compra sugerida** | Venta diaria × cobertura − stock actual, redondeado para arriba al múltiplo de compra |
| Dinero a disponer | Compra sugerida × costo, sumado por proveedor |

**Estados:** 🔴 sin stock · 🟠 urgente (se agota antes de que llegue la próxima compra) · 🟡 comprar en esta vuelta · 🟢 OK · ⚪ sin ventas en el período · ⛔ discontinuado · ⚫ ya no tiene publicación activa (no se sugiere comprar).

**Rotación (ABC):** Alta = los productos que juntos hacen el 80% de las unidades vendidas; Media = el 15% siguiente; Baja = el resto.

Todos los parámetros se cambian desde la pestaña **Configuración**.

### A tener en cuenta
- **SKU:** se toma el SKU que Aisha carga en cada publicación o variante de ML. Si una publicación no tiene SKU, se usa el número de publicación. Conviene cargar SKU en todas para ver bien cada modelo.
- **Costo:** va por unidad (una prenda, en ese color y talle). Si el proveedor vende por pack o curva de talles, cargá el costo de una prenda y en "Múltiplo" cuántas trae el pack.
- **Discontinuado:** tildalo en *Costos y proveedores* para los productos que ya no vas a reponer (fin de temporada, modelo que no se fabrica más). No aparecen en Compras sugeridas, pero sus ventas se siguen viendo.
- **Modo nocturno:** el dashboard sigue el modo claro/oscuro del celular o la compu. También se puede elegir en el menú ⋮ › Settings › Theme.
- **Celular:** está adaptado para iPhone (las tarjetas van de a dos y en Rotación hay una "Vista simple"). Tip: en Safari, Compartir › "Agregar a inicio" para tenerlo como app.
- **Ayudas:** cada campo para completar tiene un (?) con la explicación.
- Si un producto estuvo varios días sin stock, vendió menos de lo que podría y la sugerencia sale baja. En esos casos conviene redondear para arriba.
- La ganancia es estimada: descuenta la comisión de ML y el costo, pero no los envíos ni los impuestos.

## Probarlo en tu PC (opcional)

```
pip install -r requirements.txt
streamlit run app.py
```

Sin `secrets.toml`, el dashboard abre en **modo demostración** con datos de ejemplo.
