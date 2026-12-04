"""Base de datos SQLite para Yumar Importaciones.
Contiene 20 productos importados, inventario, zonas de envío e historial de conversaciones.
"""

from pathlib import Path
import os
import shutil
import sqlite3
import tempfile
import unicodedata
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
SOURCE_DB_PATH = BASE_DIR / "yumar_importaciones.db"


def _resolve_db_path() -> Path:
    """Usa el directorio temporal (/tmp en Vercel) cuando el directorio base es de solo lectura."""
    if os.environ.get("VERCEL") or not os.access(BASE_DIR, os.W_OK):
        tmp_db = Path(tempfile.gettempdir()) / "yumar_importaciones.db"
        if not tmp_db.exists() and SOURCE_DB_PATH.exists():
            shutil.copy2(SOURCE_DB_PATH, tmp_db)
        return tmp_db
    return SOURCE_DB_PATH


DB_PATH = _resolve_db_path()

PRODUCTOS_INICIALES = [
    ("YUM-HER-001", "Taladro Percutor Inalámbrico 20V", "MakitaPro", "TP-20V", "Herramientas", 389.00, "PEN", 28, 4, 8, "Pasillo A - Rack 01"),
    ("YUM-HER-002", "Esmeril Angular 4.5 Pulgadas 850W", "BoschLine", "EA-850", "Herramientas", 245.00, "PEN", 10, 3, 8, "Pasillo A - Rack 02"),
    ("YUM-HER-003", "Juego de Llaves Mixtas 24 Piezas", "StanleyMax", "LM-24P", "Herramientas", 165.00, "PEN", 42, 2, 10, "Pasillo A - Rack 03"),
    ("YUM-HER-004", "Compresora de Aire Portátil 50L", "IngcoTech", "CA-50L", "Herramientas", 690.00, "PEN", 3, 3, 5, "Pasillo A - Zona Pesada"),
    ("YUM-HER-005", "Soldadora Inverter MMA 200A", "InduWeld", "SI-200A", "Herramientas", 520.00, "PEN", 14, 2, 6, "Pasillo A - Rack 04"),
    ("YUM-ELE-001", "Cámara de Seguridad Wi-Fi Exterior 4MP", "HikVision", "CS-4MP", "Electrónica", 185.00, "PEN", 35, 5, 10, "Pasillo B - Rack 01"),
    ("YUM-ELE-002", "Router Wi-Fi 6 Doble Banda AX3000", "TPLinkPro", "AX-3000", "Electrónica", 260.00, "PEN", 9, 4, 8, "Pasillo B - Rack 02"),
    ("YUM-ELE-003", "Estabilizador de Voltaje 1200VA", "ForzaPlus", "EV-1200", "Electrónica", 135.00, "PEN", 50, 6, 12, "Pasillo B - Rack 03"),
    ("YUM-ELE-004", "Lector de Código de Barras Láser USB", "ZebraScan", "LC-100U", "Electrónica", 149.00, "PEN", 18, 0, 6, "Pasillo B - Rack 04"),
    ("YUM-ELE-005", "UPS Interactivo 1500VA Pantalla LCD", "ForzaPlus", "UP-1500", "Electrónica", 410.00, "PEN", 4, 1, 5, "Pasillo B - Rack 05"),
    ("YUM-ILU-001", "Reflector LED Exterior 100W IP66", "LumenMax", "RL-100W", "Iluminación", 79.00, "PEN", 65, 10, 15, "Pasillo C - Rack 01"),
    ("YUM-ILU-002", "Panel Solar Portátil 150W Monocristalino", "SunPower", "PS-150W", "Iluminación", 490.00, "PEN", 11, 2, 5, "Pasillo C - Rack 02"),
    ("YUM-ILU-003", "Luz de Emergencia LED 60 Leds Recargable", "LumenMax", "LE-60", "Iluminación", 55.00, "PEN", 8, 3, 10, "Pasillo C - Rack 03"),
    ("YUM-ILU-004", "Foco Industrial High Bay LED 200W", "OpaluxPro", "HB-200W", "Iluminación", 215.00, "PEN", 24, 4, 8, "Pasillo C - Rack 04"),
    ("YUM-ILU-005", "Batería Sellada AGM 12V 100Ah", "EnergyCell", "BA-12100", "Iluminación", 560.00, "PEN", 2, 2, 4, "Pasillo C - Zona Pesada"),
    ("YUM-HOG-001", "Hidrolavadora Eléctrica 1800 PSI", "KarcherHome", "HL-1800", "Hogar", 430.00, "PEN", 19, 3, 6, "Pasillo D - Rack 01"),
    ("YUM-HOG-002", "Aspiradora Industrial Seco/Húmedo 30L", "InduClean", "AI-30L", "Hogar", 340.00, "PEN", 7, 2, 6, "Pasillo D - Rack 02"),
    ("YUM-HOG-003", "Ventilador Industrial de Pie 26 Pulgadas", "AirFlow", "VI-26P", "Hogar", 275.00, "PEN", 22, 2, 8, "Pasillo D - Rack 03"),
    ("YUM-HOG-004", "Balanza Digital Comercial 40kg", "PrecisaPro", "BD-40K", "Hogar", 145.00, "PEN", 30, 5, 10, "Pasillo D - Rack 04"),
    ("YUM-HOG-005", "Deshumedecedor Portátil 20L/día", "AirDry", "DH-20L", "Hogar", 620.00, "PEN", 12, 1, 4, "Pasillo D - Rack 05"),
]

ZONAS_ENVIO_INICIALES = [
    ("Lima Metropolitana", "lima,miraflores,surco,san isidro,san borja,la molina,los olivos,comas,ate,sjl,san juan,chorrillos,barranco,lince,jesus maria,magdalena,pueblo libre,rimac,breña,brena,smp,villa el salvador,surquillo", 20.00, 500.00, "24 a 48 horas hábiles", "Flota propia de Yumar Importaciones (envío gratis desde S/ 500.00)"),
    ("Callao", "callao,bellavista,la perla,carmen de la legua,ventanilla", 25.00, 500.00, "24 a 48 horas hábiles", "Flota propia de Yumar Importaciones (envío gratis desde S/ 500.00)"),
    ("Provincia - Costa Norte", "trujillo,chiclayo,piura,chimbote,tumbes,sullana,cajamarca,norte", 45.00, None, "2 a 3 días hábiles", "Despacho en agencia de transporte autorizada (Shalom / Marvisur)"),
    ("Provincia - Centro", "huancayo,ica,huaraz,ayacucho,huanuco,cerro de pasco,centro", 50.00, None, "2 a 4 días hábiles", "Despacho en agencia de transporte autorizada"),
    ("Provincia - Sur", "arequipa,cusco,tacna,puno,juliaca,moquegua,sur", 55.00, None, "3 a 4 días hábiles", "Despacho en agencia de transporte autorizada"),
    ("Provincia - Oriente", "iquitos,pucallpa,tarapoto,puerto maldonado,moyobamba,oriente,selva", 75.00, None, "4 a 6 días hábiles", "Envío vía agencia o carga aérea coordinada"),
    ("Recojo en Almacén Central", "almacen,tienda,recojo,retiro,presencial,av argentina", 0.00, 0.00, "Mismo día hábil tras confirmación de pago", "Av. Argentina 2450, Lima (Lun-Vie 08:30-18:00, Sáb 09:00-13:00)"),
]

MOVIMIENTOS_INICIALES = [
    ("2026-11-24 09:15", "YUM-HER-001", "ENTRADA", 20, "DAM-118-2026-00412", "Carlos Mendoza", "Ingreso de importación marítima"),
    ("2026-11-24 14:30", "YUM-ELE-001", "ENTRADA", 25, "DAM-118-2026-00412", "Carlos Mendoza", "Ingreso de importación marítima"),
    ("2026-11-25 10:10", "YUM-HER-002", "SALIDA", 5, "GR-001-00281", "Lucía Paredes", "Despacho a cliente corporativo Lima"),
    ("2026-11-25 16:40", "YUM-ILU-001", "SALIDA", 12, "GR-001-00285", "Lucía Paredes", "Despacho mayorista provincia"),
    ("2026-11-26 11:05", "YUM-HER-004", "SALIDA", 3, "GR-001-00290", "Carlos Mendoza", "Reserva confirmada pendiente de entrega"),
    ("2026-11-26 15:20", "YUM-ELE-005", "AJUSTE", -1, "AJ-2026-019", "Jefatura Almacén", "Unidad dañada derivada a servicio técnico"),
    ("2026-11-27 08:50", "YUM-HOG-001", "DEVOLUCION", 2, "RMA-2026-008", "Lucía Paredes", "Retorno con empaque sellado en buen estado"),
]


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _get_connection(read_only: bool = True) -> sqlite3.Connection:
    if read_only and DB_PATH.exists():
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    else:
        conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Crea las tablas e inserta los 20 productos y zonas de envío si aún no existen."""
    with _get_connection(read_only=False) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS productos (
                sku TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                marca TEXT NOT NULL,
                modelo TEXT NOT NULL,
                categoria TEXT NOT NULL,
                precio_unitario REAL NOT NULL,
                moneda TEXT NOT NULL,
                stock_fisico INTEGER NOT NULL,
                stock_reservado INTEGER NOT NULL,
                stock_minimo INTEGER NOT NULL,
                ubicacion TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS zonas_envio (
                zona TEXT PRIMARY KEY,
                palabras_clave TEXT NOT NULL,
                tarifa REAL NOT NULL,
                gratis_desde REAL,
                tiempo_entrega TEXT NOT NULL,
                detalle TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS movimientos_inventario (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                sku TEXT NOT NULL,
                tipo TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                documento TEXT NOT NULL,
                responsable TEXT NOT NULL,
                observacion TEXT,
                FOREIGN KEY (sku) REFERENCES productos(sku)
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO productos (
                    sku, nombre, marca, modelo, categoria,
                    precio_unitario, moneda, stock_fisico,
                    stock_reservado, stock_minimo, ubicacion
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                PRODUCTOS_INICIALES,
            )
        zcount = conn.execute("SELECT COUNT(*) FROM zonas_envio").fetchone()[0]
        if zcount == 0:
            conn.executemany(
                """
                INSERT INTO zonas_envio (
                    zona, palabras_clave, tarifa, gratis_desde, tiempo_entrega, detalle
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                ZONAS_ENVIO_INICIALES,
            )
        mcount = conn.execute("SELECT COUNT(*) FROM movimientos_inventario").fetchone()[0]
        if mcount == 0:
            conn.executemany(
                """
                INSERT INTO movimientos_inventario (
                    fecha, sku, tipo, cantidad, documento, responsable, observacion
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                MOVIMIENTOS_INICIALES,
            )
        # Tabla de historial de conversaciones
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                agent_key TEXT NOT NULL,
                rol TEXT NOT NULL,
                mensaje TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_session ON conversaciones(session_id, agent_key)")
        conn.commit()


def _row_to_product(row: sqlite3.Row) -> dict:
    disponible = max(0, row["stock_fisico"] - row["stock_reservado"])
    if disponible == 0:
        estado = "Sin stock"
    elif disponible <= row["stock_minimo"]:
        estado = "Bajo"
    else:
        estado = "Normal"
    return {
        "sku": row["sku"],
        "nombre": row["nombre"],
        "marca": row["marca"],
        "modelo": row["modelo"],
        "categoria": row["categoria"],
        "precio_unitario": row["precio_unitario"],
        "moneda": row["moneda"],
        "stock_fisico": row["stock_fisico"],
        "stock_reservado": row["stock_reservado"],
        "stock_disponible": disponible,
        "stock_minimo": row["stock_minimo"],
        "ubicacion": row["ubicacion"],
        "estado": estado,
    }


def list_all_products() -> list[dict]:
    init_db()
    with _get_connection(read_only=True) as conn:
        rows = conn.execute("SELECT * FROM productos ORDER BY categoria, sku").fetchall()
    return [_row_to_product(r) for r in rows]


def list_low_stock_products() -> list[dict]:
    init_db()
    with _get_connection(read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT * FROM productos
            WHERE (stock_fisico - stock_reservado) <= stock_minimo
            ORDER BY (stock_fisico - stock_reservado) ASC, sku
            """
        ).fetchall()
    return [_row_to_product(r) for r in rows]


def list_shipping_zones() -> list[dict]:
    init_db()
    with _get_connection(read_only=True) as conn:
        rows = conn.execute("SELECT * FROM zonas_envio").fetchall()
    return [dict(r) for r in rows]


def list_recent_movements(sku: str | None = None, limit: int = 10) -> list[dict]:
    """Consulta movimientos de inventario usando SQL parametrizado de solo lectura."""
    init_db()
    with _get_connection(read_only=True) as conn:
        if sku:
            rows = conn.execute(
                """
                SELECT m.*, p.nombre AS producto_nombre
                FROM movimientos_inventario m
                JOIN productos p ON p.sku = m.sku
                WHERE m.sku = ?
                ORDER BY m.fecha DESC, m.id DESC
                LIMIT ?
                """,
                (sku, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT m.*, p.nombre AS producto_nombre
                FROM movimientos_inventario m
                JOIN productos p ON p.sku = m.sku
                ORDER BY m.fecha DESC, m.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def find_shipping_zone(query_text: str) -> dict | None:
    norm = _normalize(query_text)
    for zone in list_shipping_zones():
        for kw in zone["palabras_clave"].split(","):
            if kw.strip() and kw.strip() in norm:
                return zone
    return None


def search_products(query_text: str) -> list[dict]:
    """Busca productos por SKU exacto, modelo, categoría o palabras clave del nombre."""
    init_db()
    norm_q = _normalize(query_text)
    products = list_all_products()

    # Coincidencia directa por SKU o modelo
    exact = [
        p for p in products
        if _normalize(p["sku"]) in norm_q or _normalize(p["modelo"]) in norm_q
    ]
    if exact:
        return exact

    # Coincidencia por categoría explícita
    cat_matches = [p for p in products if _normalize(p["categoria"]) in norm_q]
    if cat_matches:
        return cat_matches

    stopwords = {
        "hola", "buenos", "buenas", "quiero", "cotizar", "cotizacion", "precio", "precios",
        "cuesta", "cuestan", "vale", "stock", "tienen", "tenemos", "productos", "producto",
        "cuanto", "cuantos", "cuantas", "unidades", "unidad", "para", "sobre", "dame",
        "enviar", "envio", "lima", "callao", "provincia", "por", "favor", "yumar",
        "necesito", "busco", "hay", "con", "sin", "del", "las", "los", "una", "uno", "unos",
        "que", "cual", "cuales", "como", "donde", "esta", "estan", "disponible", "disponibles",
        "reporte", "resumen", "minimo", "agotarse", "bajo", "marca", "modelo", "sku",
        "codigo", "arequipa", "trujillo", "cusco", "piura", "chiclayo", "iquitos", "huancayo",
    }
    raw_tokens = [t for t in norm_q.replace("/", " ").replace("-", " ").split() if len(t) >= 3 and t not in stopwords]

    tokens = []
    for t in raw_tokens:
        tokens.append(t)
        if t.endswith("es") and len(t) > 4:
            tokens.append(t[:-2])
        elif t.endswith("s") and len(t) > 3:
            tokens.append(t[:-1])

    scored: list[tuple[int, dict]] = []
    for p in products:
        haystack = _normalize(f"{p['nombre']} {p['marca']} {p['modelo']} {p['categoria']}")
        hits = sum(1 for tok in set(tokens) if tok in haystack)
        if hits > 0:
            scored.append((hits, p))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored]


# ─── HISTORIAL DE CONVERSACIONES ──────────────────────────────────────────────

def save_message(session_id: str, agent_key: str, rol: str, mensaje: str) -> None:
    """Guarda un mensaje (user o bot) en el historial de conversaciones."""
    init_db()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _get_connection(read_only=False) as conn:
        conn.execute(
            """
            INSERT INTO conversaciones (session_id, agent_key, rol, mensaje, timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, agent_key, rol, mensaje, ts),
        )
        conn.commit()


def get_history(session_id: str, agent_key: str) -> list[dict]:
    """Devuelve todos los mensajes de una sesión ordenados cronológicamente."""
    init_db()
    with _get_connection(read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT id, rol, mensaje, timestamp
            FROM conversaciones
            WHERE session_id = ? AND agent_key = ?
            ORDER BY id ASC
            """,
            (session_id, agent_key),
        ).fetchall()
    return [dict(r) for r in rows]


def get_all_sessions(agent_key: str) -> list[dict]:
    """Devuelve la lista de sesiones únicas para un agente, con resumen del primer mensaje y fecha."""
    init_db()
    with _get_connection(read_only=True) as conn:
        rows = conn.execute(
            """
            SELECT
                session_id,
                MIN(timestamp) AS inicio,
                MAX(timestamp) AS ultimo,
                COUNT(*) AS total_mensajes,
                (
                    SELECT mensaje FROM conversaciones c2
                    WHERE c2.session_id = c1.session_id
                      AND c2.agent_key = c1.agent_key
                      AND c2.rol = 'user'
                    ORDER BY c2.id ASC
                    LIMIT 1
                ) AS primer_mensaje
            FROM conversaciones c1
            WHERE agent_key = ?
            GROUP BY session_id
            ORDER BY MAX(timestamp) DESC
            """,
            (agent_key,),
        ).fetchall()
    return [dict(r) for r in rows]


if __name__ == "__main__":
    init_db()
    print(f"BD inicializada en {DB_PATH} con {len(list_all_products())} productos y {len(list_shipping_zones())} zonas.")
