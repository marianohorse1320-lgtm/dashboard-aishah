/**
 * Mercado Libre → Google Sheets (base de datos del dashboard de Aisha)
 * ------------------------------------------------------------------
 * - Trae las ventas (con SKU y variante) y el stock de todas las publicaciones.
 * - Guarda costos, proveedores y configuración de compras.
 * - Expone una pequeña API (protegida con clave) que usa el dashboard de Streamlit.
 * No usa IA y corre gratis en los servidores de Google.
 * Pasos: configurar() → abrir el link del registro → sincronizarTodo() → activarActualizacionDiaria().
 */

const TZ = 'America/Argentina/Buenos_Aires';
const DIAS_PRIMERA_CARGA = 365;  // historial de ventas que se trae la primera vez
const DIAS_ACTUALIZACION = 45;   // cada sincronización vuelve a traer estos días
const HORA_ACTUALIZACION = 7;

const HOJAS = {
  ventas: { nombre: 'Ventas', cols: ['Fecha', 'Mes', 'Orden', 'Estado', 'SKU', 'Producto', 'Variante', 'Publicación', 'Variación', 'Cantidad', 'Precio unitario', 'Subtotal', 'Comisión ML', 'Comprador', 'Pack'], texto: ['Mes', 'Orden', 'SKU', 'Publicación', 'Variación', 'Pack'] },
  stock: { nombre: 'Stock', cols: ['SKU', 'Producto', 'Variante', 'Publicación', 'Variación', 'Estado', 'Stock', 'Precio', 'Producto de usuario', 'Foto', 'Link'], texto: ['SKU', 'Publicación', 'Variación', 'Producto de usuario'] },
  productos: { nombre: 'Productos', cols: ['SKU', 'Descripción', 'Costo', 'Proveedor', 'Múltiplo de compra', 'Discontinuado'], texto: ['SKU'] },
  proveedores: { nombre: 'Proveedores', cols: ['Proveedor', 'Contacto', 'Teléfono', 'Notas'], texto: ['Teléfono'] },
  config: { nombre: 'Config', cols: ['Parámetro', 'Valor', 'Descripción'], texto: [] }
};

const CONFIG_INICIAL = [
  ['frecuencia_compra_dias', 15, 'Cada cuántos días hace las compras'],
  ['demora_entrega_dias', 3, 'Días que tarda en llegar la mercadería desde que compra'],
  ['stock_seguridad_dias', 3, 'Días extra de stock como colchón'],
  ['ventana_analisis_dias', 90, 'Días de ventas que se usan para calcular la rotación']
];

const props = () => PropertiesService.getScriptProperties();

/* ===================== CONFIGURACIÓN (se ejecuta desde el editor) ===================== */

// Planilla donde se guardan los datos
const SHEET_ID = '1j0xZEPjMuNJGa3vqhL97vBox0QTuZfHsllDRNnXcuyM';

function libro() {
  return SpreadsheetApp.openById(SHEET_ID);
}

/**
 * Paso 1: guarda los datos de la app de Mercado Libre (se completan una sola vez,
 * se ejecuta y después se pueden borrar de acá: quedan guardados en las propiedades del proyecto).
 */
function configurar() {
  const APP = {
    CLIENT_ID: '',
    CLIENT_SECRET: '',
    REDIRECT_URI: ''   // URL de la aplicación web (termina en /exec)
  };
  const p = props();
  Object.keys(APP).forEach(k => { if (APP[k]) p.setProperty(k, APP[k]); });
  if (!p.getProperty('API_KEY')) p.setProperty('API_KEY', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  prepararHojas();
  Logger.log('Link para conectar Mercado Libre:\n' + linkAutorizacion());
  Logger.log('Clave del dashboard (API_KEY): ' + p.getProperty('API_KEY'));
}

function linkAutorizacion() {
  const p = props();
  return 'https://auth.mercadolibre.com.ar/authorization?response_type=code'
    + '&client_id=' + encodeURIComponent(p.getProperty('CLIENT_ID') || '')
    + '&redirect_uri=' + encodeURIComponent(p.getProperty('REDIRECT_URI') || '');
}

/** Paso 3: programa la sincronización diaria. */
function activarActualizacionDiaria() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'sincronizarTodo')
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('sincronizarTodo').timeBased().everyDays(1).atHour(HORA_ACTUALIZACION).create();
  Logger.log('Sincronización diaria activada (' + HORA_ACTUALIZACION + ' h).');
}

/* ===================== WEB APP: OAUTH + API DEL DASHBOARD ===================== */

function doGet(e) {
  const p = (e && e.parameter) || {};
  const msg = (t) => HtmlService.createHtmlOutput('<h2 style="font-family:Arial">' + t + '</h2>');
  if (p.error) return msg('Mercado Libre no autorizó la conexión: ' + p.error);
  if (!p.code) return msg('Servicio activo.');
  const pr = props();
  const data = pedirToken({
    grant_type: 'authorization_code',
    client_id: pr.getProperty('CLIENT_ID'),
    client_secret: pr.getProperty('CLIENT_SECRET'),
    code: p.code,
    redirect_uri: pr.getProperty('REDIRECT_URI')
  });
  if (!data.refresh_token) {
    return msg('Conectado, pero Mercado Libre no devolvió refresh_token. Activá el permiso "offline_access" en la app y volvé a conectar.');
  }
  pr.setProperties({ REFRESH_TOKEN: data.refresh_token, USER_ID: String(data.user_id) });
  CacheService.getScriptCache().put('ACCESS_TOKEN', data.access_token, 5 * 60 * 60);
  return msg('✅ Cuenta conectada. Ya podés cerrar esta pestaña.');
}

function doPost(e) {
  let body = {};
  try { body = JSON.parse(e.postData.contents); } catch (err) { return json({ ok: false, error: 'Pedido inválido' }); }
  const clave = props().getProperty('API_KEY');
  if (!clave || body.key !== clave) return json({ ok: false, error: 'Clave inválida' });
  try {
    switch (body.action) {
      case 'datos':
        return json(Object.assign({ ok: true }, leerTodo()));
      case 'sincronizar':
        sincronizarTodo();
        return json({ ok: true });
      case 'guardarProductos':
        escribirTabla(HOJAS.productos, body.filas || []);
        return json({ ok: true });
      case 'guardarProveedores':
        escribirTabla(HOJAS.proveedores, body.filas || []);
        return json({ ok: true });
      case 'guardarConfig':
        guardarConfig(body.config || {});
        return json({ ok: true });
      default:
        return json({ ok: false, error: 'Acción desconocida: ' + body.action });
    }
  } catch (err) {
    return json({ ok: false, error: String((err && err.message) || err) });
  }
}

function json(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

/* ===================== HOJAS ===================== */

function hoja(def) {
  const ss = libro();
  let h = ss.getSheetByName(def.nombre);
  if (!h) {
    h = ss.insertSheet(def.nombre);
    h.getRange(1, 1, 1, def.cols.length).setValues([def.cols]).setFontWeight('bold').setBackground('#FFF159');
    h.setFrozenRows(1);
  } else {
    // Si se agregaron columnas nuevas, actualiza los encabezados
    const enc = h.getRange(1, 1, 1, def.cols.length).getValues()[0];
    if (enc.join('|') !== def.cols.join('|')) {
      h.getRange(1, 1, 1, def.cols.length).setValues([def.cols]).setFontWeight('bold').setBackground('#FFF159');
    }
  }
  return h;
}

function prepararHojas() {
  Object.keys(HOJAS).forEach(k => hoja(HOJAS[k]));
  const c = hoja(HOJAS.config);
  if (c.getLastRow() < 2) c.getRange(2, 1, CONFIG_INICIAL.length, 3).setValues(CONFIG_INICIAL);
}

/** Devuelve la hoja como lista de objetos {columna: valor}. */
function leerTabla(def) {
  const h = hoja(def);
  if (h.getLastRow() < 2) return [];
  const valores = h.getRange(1, 1, h.getLastRow(), def.cols.length).getValues();
  valores.shift();
  return valores
    .filter(r => r.some(v => v !== '' && v !== null))
    .map(r => {
      const o = {};
      def.cols.forEach((c, i) => { o[c] = r[i] instanceof Date ? r[i].toISOString() : r[i]; });
      return o;
    });
}

/** Reemplaza el contenido de la hoja con una lista de objetos. */
function escribirTabla(def, filas) {
  const h = hoja(def);
  const n = def.cols.length;
  h.getRange(2, 1, Math.max(h.getMaxRows() - 1, 1), n).clearContent();
  const datos = filas.map(o => def.cols.map(c => (o[c] === undefined || o[c] === null) ? '' : o[c]));
  const fin = Math.max(datos.length, 1) + 1;
  def.texto.forEach(c => {
    const col = def.cols.indexOf(c) + 1;
    h.getRange(2, col, fin - 1, 1).setNumberFormat('@');
  });
  if (datos.length) h.getRange(2, 1, datos.length, n).setValues(datos);
}

function leerConfig() {
  const cfg = {};
  CONFIG_INICIAL.forEach(r => { cfg[r[0]] = r[1]; });
  leerTabla(HOJAS.config).forEach(r => { if (r['Parámetro']) cfg[r['Parámetro']] = r['Valor']; });
  return cfg;
}

function guardarConfig(nueva) {
  const actual = leerConfig();
  Object.keys(nueva).forEach(k => { actual[k] = nueva[k]; });
  const desc = {};
  CONFIG_INICIAL.forEach(r => { desc[r[0]] = r[2]; });
  escribirTabla(HOJAS.config, Object.keys(actual).map(k => ({ 'Parámetro': k, 'Valor': actual[k], 'Descripción': desc[k] || '' })));
}

function leerTodo() {
  prepararHojas();
  return {
    ventas: leerTabla(HOJAS.ventas),
    stock: leerTabla(HOJAS.stock),
    productos: leerTabla(HOJAS.productos),
    proveedores: leerTabla(HOJAS.proveedores),
    config: leerConfig(),
    actualizado: props().getProperty('ULTIMA_SYNC') || ''
  };
}

/* ===================== ACCESO A MERCADO LIBRE ===================== */

function pedirToken(payload) {
  const r = UrlFetchApp.fetch('https://api.mercadolibre.com/oauth/token', {
    method: 'post', payload: payload, muteHttpExceptions: true,
    headers: { accept: 'application/json' }
  });
  const data = JSON.parse(r.getContentText());
  if (r.getResponseCode() !== 200) {
    throw new Error('Error de Mercado Libre al pedir el token (' + r.getResponseCode() + '): '
      + (data.message || r.getContentText()) + '. Si persiste, volvé a conectar la cuenta (función configurar).');
  }
  return data;
}

function obtenerAccessToken() {
  const cache = CacheService.getScriptCache();
  const enCache = cache.get('ACCESS_TOKEN');
  if (enCache) return enCache;
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const otraVez = cache.get('ACCESS_TOKEN');
    if (otraVez) return otraVez;
    const p = props();
    const refresh = p.getProperty('REFRESH_TOKEN');
    if (!refresh) throw new Error('Falta conectar la cuenta: ejecutá configurar() y abrí el link del registro.');
    const data = pedirToken({
      grant_type: 'refresh_token',
      client_id: p.getProperty('CLIENT_ID'),
      client_secret: p.getProperty('CLIENT_SECRET'),
      refresh_token: refresh
    });
    p.setProperty('REFRESH_TOKEN', data.refresh_token); // Mercado Libre entrega uno nuevo cada vez
    cache.put('ACCESS_TOKEN', data.access_token, 5 * 60 * 60);
    return data.access_token;
  } finally {
    lock.releaseLock();
  }
}

function api(ruta) {
  for (let intento = 1; intento <= 4; intento++) {
    const r = UrlFetchApp.fetch('https://api.mercadolibre.com' + ruta, {
      headers: { Authorization: 'Bearer ' + obtenerAccessToken() },
      muteHttpExceptions: true
    });
    const codigo = r.getResponseCode();
    if (codigo === 200) return JSON.parse(r.getContentText());
    if (codigo === 401) { CacheService.getScriptCache().remove('ACCESS_TOKEN'); continue; }
    if (codigo === 429 || codigo >= 500) { Utilities.sleep(2000 * intento); continue; }
    throw new Error('Error ' + codigo + ' en ' + ruta + ': ' + r.getContentText());
  }
  throw new Error('Mercado Libre no respondió después de varios intentos: ' + ruta);
}

function atributo(lista, id) {
  const a = (lista || []).filter(x => x.id === id)[0];
  return a ? (a.value_name || '') : '';
}

/* ===================== SINCRONIZACIÓN ===================== */

function sincronizarTodo() {
  const lock = LockService.getScriptLock();
  lock.waitLock(300000);
  try {
    prepararHojas();
    const userId = props().getProperty('USER_ID');
    if (!userId) throw new Error('Falta conectar la cuenta: ejecutá configurar() y abrí el link del registro.');
    const stock = sincronizarStock(userId);
    const ventas = sincronizarVentas(userId);
    completarProductos(stock, ventas);
    props().setProperty('ULTIMA_SYNC', Utilities.formatDate(new Date(), TZ, 'dd/MM/yyyy HH:mm'));
  } finally {
    lock.releaseLock();
  }
}

function traducirEstado(s) {
  return ({ paid: 'Pagada', cancelled: 'Cancelada', confirmed: 'Confirmada',
            payment_required: 'Pago pendiente', payment_in_process: 'Pago en proceso',
            partially_paid: 'Pago parcial', partially_refunded: 'Devolución parcial',
            pending_cancel: 'Cancelación pendiente', invalid: 'Inválida',
            active: 'Activa', paused: 'Pausada', closed: 'Finalizada' })[s] || s;
}

function sincronizarVentas(userId) {
  const def = HOJAS.ventas;
  const actuales = leerTabla(def);
  const primeraVez = actuales.length === 0;
  const clave = o => String(o['Orden']) + '|' + String(o['Publicación']) + '|' + String(o['Variación']);
  const filas = new Map();
  actuales.forEach(o => filas.set(clave(o), o));

  const dias = primeraVez ? DIAS_PRIMERA_CARGA : DIAS_ACTUALIZACION;
  const desde = Utilities.formatDate(new Date(Date.now() - dias * 86400000), TZ, "yyyy-MM-dd'T'00:00:00.000-03:00");

  let offset = 0, total = 1;
  while (offset < total) {
    const res = api('/orders/search?seller=' + userId
      + '&order.date_created.from=' + encodeURIComponent(desde)
      + '&sort=date_desc&limit=50&offset=' + offset);
    total = res.paging ? res.paging.total : 0;
    const ordenes = res.results || [];
    if (!ordenes.length) break;
    ordenes.forEach(o => {
      const fecha = new Date(o.date_created);
      (o.order_items || []).forEach(oi => {
        const it = oi.item || {};
        const variacion = it.variation_id ? String(it.variation_id) : '';
        const sku = it.seller_sku || it.seller_custom_field || (variacion ? it.id + '-' + variacion : it.id);
        const cant = Number(oi.quantity) || 0;
        const precio = Number(oi.unit_price) || 0;
        const fila = {
          'Fecha': fecha.toISOString(),
          'Mes': Utilities.formatDate(fecha, TZ, 'yyyy-MM'),
          'Orden': String(o.id),
          'Estado': traducirEstado(o.status),
          'SKU': String(sku),
          'Producto': it.title || '',
          'Variante': (it.variation_attributes || []).map(a => a.value_name).join(' / '),
          'Publicación': it.id || '',
          'Variación': variacion,
          'Cantidad': cant,
          'Precio unitario': precio,
          'Subtotal': cant * precio,
          'Comisión ML': (Number(oi.sale_fee) || 0) * cant,
          'Comprador': (o.buyer && o.buyer.nickname) || '',
          'Pack': o.pack_id ? String(o.pack_id) : ''
        };
        filas.set(clave(fila), fila);
      });
    });
    offset += 50;
  }

  const lista = Array.from(filas.values()).map(o => {
    o['Fecha'] = new Date(o['Fecha']);
    return o;
  }).sort((a, b) => b['Fecha'] - a['Fecha']);
  escribirTabla(def, lista);
  hoja(def).getRange('A2:A' + (lista.length + 1)).setNumberFormat('dd/MM/yyyy HH:mm');
  return lista;
}

function sincronizarStock(userId) {
  // 1) IDs de publicaciones activas y pausadas (las sin stock suelen quedar pausadas)
  const ids = [];
  ['active', 'paused'].forEach(estado => {
    let offset = 0, total = 1;
    while (offset < total && offset < 1000) {
      const r = api('/users/' + userId + '/items/search?status=' + estado + '&limit=100&offset=' + offset);
      total = r.paging ? r.paging.total : 0;
      const res = r.results || [];
      if (!res.length) break;
      res.forEach(id => ids.push(id));
      offset += 100;
    }
  });

  // 2) Detalle de cada publicación (el endpoint /items?ids= fue dado de baja por Mercado Libre)
  const filas = [];
  ids.forEach(id => {
    let it;
    try { it = api('/items/' + id + '?include_attributes=all'); }
    catch (e) { Logger.log('No se pudo leer ' + id + ': ' + e.message); return; }
    {
      const vars = it.variations || [];
      const pics = it.pictures || [];
      const fotoDe = pid => { const p = pics.filter(x => x.id === pid)[0]; return p ? (p.secure_url || p.url || '') : ''; };
      const fotoItem = (pics[0] && (pics[0].secure_url || pics[0].url)) || it.secure_thumbnail || it.thumbnail || '';
      if (vars.length) {
        vars.forEach(v => {
          const sku = v.seller_custom_field || atributo(v.attributes, 'SELLER_SKU') || (it.id + '-' + v.id);
          filas.push({
            'SKU': String(sku), 'Producto': it.title,
            'Variante': (v.attribute_combinations || []).map(a => a.value_name).join(' / '),
            'Publicación': it.id, 'Variación': String(v.id), 'Estado': traducirEstado(it.status),
            'Stock': Number(v.available_quantity) || 0, 'Precio': Number(v.price || it.price) || 0,
            'Producto de usuario': v.user_product_id || '',
            'Foto': fotoDe((v.picture_ids || [])[0]) || fotoItem,
            'Link': it.permalink || ''
          });
        });
      } else {
        const sku = it.seller_custom_field || atributo(it.attributes, 'SELLER_SKU') || it.id;
        filas.push({
          'SKU': String(sku), 'Producto': it.title, 'Variante': '',
          'Publicación': it.id, 'Variación': '', 'Estado': traducirEstado(it.status),
          'Stock': Number(it.available_quantity) || 0, 'Precio': Number(it.price) || 0,
          'Producto de usuario': it.user_product_id || '',
          'Foto': fotoItem,
          'Link': it.permalink || ''
        });
      }
    }
  });
  escribirTabla(HOJAS.stock, filas);
  return filas;
}

/** Agrega a "Productos" los SKU nuevos (sin pisar costos ni proveedores ya cargados). */
function completarProductos(stock, ventas) {
  const productos = leerTabla(HOJAS.productos);
  const existentes = new Set(productos.map(p => String(p['SKU'])));
  const agregar = (sku, desc) => {
    sku = String(sku);
    if (!sku || existentes.has(sku)) return;
    existentes.add(sku);
    productos.push({ 'SKU': sku, 'Descripción': desc, 'Costo': '', 'Proveedor': '', 'Múltiplo de compra': 1, 'Discontinuado': false });
  };
  const enStock = new Set(stock.map(s => s['Publicación'] + '|' + s['Variación']));
  stock.forEach(s => agregar(s['SKU'], s['Producto'] + (s['Variante'] ? ' — ' + s['Variante'] : '')));
  // Ventas de publicaciones que ya no existen (las activas ya se tomaron del stock con su SKU actual)
  ventas.forEach(v => {
    if (enStock.has(v['Publicación'] + '|' + v['Variación'])) return;
    agregar(v['SKU'], v['Producto'] + (v['Variante'] ? ' — ' + v['Variante'] : ''));
  });
  escribirTabla(HOJAS.productos, productos);
}
