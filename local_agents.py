"""Motor de respuestas con contexto conversacional independiente por agente
para ImportBot (Asistente de Ventas) y StockBot (Agente de Inventario) de Yumar Importaciones.
"""

from datetime import datetime
import re
import unicodedata

from database import (
    find_shipping_zone,
    list_all_products,
    list_low_stock_products,
    list_shipping_zones,
    search_products,
)


def _normalize(text: str) -> str:
    """Convierte a minúsculas y elimina tildes para coincidencia robusta."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _has_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(kw)}\b", text) for kw in keywords)


def _extract_quantity(raw_message: str) -> int | None:
    """Extrae la cantidad solicitada evitando confundir vatios, voltios o modelos."""
    norm = _normalize(raw_message)
    unit_match = re.search(
        r"\b(\d{1,4})\s*(?:unidades?|und\.?|u\.?|cajas?|pzas?|piezas?|"
        r"taladros?|esmeriles?|juegos?|compresoras?|soldadoras?|camaras?|"
        r"routers?|estabilizadores?|lectores?|ups|reflectores?|paneles?|"
        r"luces?|focos?|baterias?|hidrolavadoras?|aspiradoras?|ventiladores?|"
        r"balanzas?|deshumedecedores?)\b",
        norm,
    )
    if unit_match:
        qty = int(unit_match.group(1))
        return qty if qty > 0 else None

    verb_match = re.search(
        r"\b(?:cotizar|cotizacion\s+de|cotizame|quiero|necesito|dame|comprar|precio\s+de|por)\s+(\d{1,4})\b",
        norm,
    )
    if verb_match:
        qty = int(verb_match.group(1))
        return qty if qty > 0 else None

    return None


def _format_money(amount: float) -> str:
    return f"S/ {amount:,.2f}"


def _format_shipping_table() -> str:
    lines = ["Zonas y tarifas de envío de Yumar Importaciones:"]
    for z in list_shipping_zones():
        tarifa_txt = "Gratis" if z["tarifa"] == 0 else _format_money(z["tarifa"])
        extra = f" (gratis desde {_format_money(z['gratis_desde'])})" if z["gratis_desde"] else ""
        lines.append(
            f"- {z['zona']}: {tarifa_txt}{extra} | Entrega: {z['tiempo_entrega']} | {z['detalle']}"
        )
    return "\n".join(lines)


def _format_catalog(products: list[dict], title: str) -> str:
    lines = [title]
    current_cat = None
    for p in products:
        if p["categoria"] != current_cat:
            current_cat = p["categoria"]
            lines.append(f"\n[{current_cat}]")
        disp = f"{p['stock_disponible']} u. disponibles" if p["stock_disponible"] > 0 else "Sin stock disponible"
        lines.append(
            f"- {p['sku']} | {p['nombre']} ({p['marca']} {p['modelo']}) — {_format_money(p['precio_unitario'])} | {disp}"
        )
    return "\n".join(lines)


def _build_quote(product: dict, qty: int, zone: dict | None) -> str:
    subtotal = product["precio_unitario"] * qty
    lines = [
        "Cotización referencial – Yumar Importaciones",
        f"Producto: {product['nombre']} ({product['marca']} {product['modelo']} | SKU: {product['sku']})",
        f"Cantidad: {qty} unidad(es)",
        f"Precio unitario: {_format_money(product['precio_unitario'])}",
        f"Subtotal: {_format_money(subtotal)}",
    ]

    if zone is not None:
        if zone["gratis_desde"] is not None and subtotal >= zone["gratis_desde"]:
            envio_cost = 0.0
            envio_txt = f"Gratis ({zone['zona']} por compra >= {_format_money(zone['gratis_desde'])})"
        else:
            envio_cost = zone["tarifa"]
            envio_txt = f"{_format_money(envio_cost)} ({zone['zona']} — {zone['tiempo_entrega']})"
        lines.append(f"Envío: {envio_txt}")
        lines.append(f"Total estimado: {_format_money(subtotal + envio_cost)}")
    else:
        lines.append("Envío: Pendiente (indícame tu distrito o ciudad para calcular la tarifa exacta)")

    lines.append("Vigencia: 5 días hábiles (sujeta a confirmación de disponibilidad)")

    if product["stock_disponible"] == 0:
        lines.append(
            "Aviso de stock: Actualmente este producto figura sin stock disponible (0 u.). "
            "No prometemos reserva ni entrega inmediata sin confirmación de reposición."
        )
    elif qty > product["stock_disponible"]:
        lines.append(
            f"Aviso de stock: Solicitaste {qty} u., pero actualmente solo hay {product['stock_disponible']} u. disponibles. "
            "Puedo derivarte con un asesor para confirmar la diferencia."
        )
    else:
        lines.append(
            f"Disponibilidad confirmada: {product['stock_disponible']} u. en almacén. "
            "Esta cotización queda sujeta a confirmación final de condiciones por un asesor."
        )

    return "\n".join(lines)


def _extract_name(raw_message: str) -> str | None:
    """Extrae el nombre propio de saludos como 'Hola, me llamo José' o 'Hola soy María'."""
    text = _normalize(raw_message)
    # Patrones: "me llamo X", "soy X", "mi nombre es X", "hola X" (solo si es saludo)
    patterns = [
        r"me llamo\s+([a-záéíóúüñ]{2,20})",
        r"mi nombre es\s+([a-záéíóúüñ]{2,20})",
        r"soy\s+([a-záéíóúüñ]{2,20})",
        r"(?:hola|buenas?|buenos?)[,!\s]+([a-záéíóúüñ]{2,20})\b",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            candidate = m.group(1).capitalize()
            # Filtrar palabras comunes que no son nombres
            NO_NAMES = {"importbot", "stockbot", "yumar", "bot", "agente", "asesor",
                        "todos", "todo", "para", "con", "que", "como", "dias", "tarde",
                        "dias", "noches", "tardes", "dias", "buenas", "buenos"}
            if candidate.lower() not in NO_NAMES:
                return candidate
    return None


def _handle_memory_question(raw_message: str, prior_questions: list[str]) -> str | None:
    """Responde preguntas sobre consultas anteriores en la conversación actual."""
    text = _normalize(raw_message)

    asks_history = _has_any(
        text,
        (
            "primera pregunta", "primer pregunta", "primero que te pregunte",
            "primero te pregunte", "pregunta inicial", "primera consulta",
            "pregunta anterior", "ultima pregunta", "te pregunte antes",
            "que te pregunte", "cual fue mi pregunta", "historial",
            "preguntas anteriores", "resumen de preguntas",
        ),
    ) or (
        ("primera" in text or "primero" in text or "anterior" in text or "antes" in text)
        and ("pregunta" in text or "pregunte" in text or "consulta" in text or "dije" in text or "consulte" in text)
    )

    if not asks_history:
        return None

    if not prior_questions:
        return (
            "Esta es la primera pregunta que me haces en esta conversación; "
            "todavía no tengo consultas anteriores registradas."
        )

    if "primera" in text or "primero" in text or "inicial" in text:
        return f"La primera pregunta que me hiciste en esta conversación fue:\n\"{prior_questions[0]}\""

    if "anterior" in text or "ultima" in text or "antes" in text or "recien" in text or "previa" in text:
        return f"Tu pregunta anterior fue:\n\"{prior_questions[-1]}\""

    lines = ["Estas son las preguntas que me hiciste hasta ahora en esta conversación:"]
    for idx, q in enumerate(prior_questions, start=1):
        lines.append(f"{idx}. \"{q}\"")
    return "\n".join(lines)


def _is_contextual_followup(text: str) -> bool:
    return _has_any(
        text,
        (
            "ese", "esa", "eso", "mismo", "misma", "tambien", "y para", "y a",
            "y cuanto", "cuanto seria", "cuanto sale", "su ubicacion", "donde esta",
            "su stock", "y su", "su precio", "dame su", "cotizame", "cotizalo",
        ),
    )


def _reply_importbot(raw_message: str, state: dict) -> str:
    """Responde consultas comerciales manteniendo el contexto de ImportBot."""
    prior_questions: list[str] = state.setdefault("user_questions", [])

    # Detectar nombre del usuario
    detected_name = _extract_name(raw_message)
    if detected_name:
        state["user_name"] = detected_name

    user_name = state.get("user_name")
    name_greeting = f", {user_name}" if user_name else ""

    # Si es solo un saludo (sin consulta), responder con presentación personalizada
    text_norm = _normalize(raw_message)
    is_introduction = bool(re.search(r"\bme llamo\b|\bmi nombre es\b|\bme dicen\b|\bme llaman\b", text_norm))
    is_just_greeting = _has_any(text_norm, ("hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "saludos", "hey")) and len(raw_message.strip().split()) <= 6
    no_query = not _has_any(text_norm, ("producto", "precio", "envio", "stock", "cotiz", "catalogo", "cuanto", "cuantos"))

    if (is_introduction or is_just_greeting) and no_query:
        if detected_name:
            return (
                f"¡Hola, {detected_name}! 😊 Mucho gusto. Soy ImportBot, el Asistente de Ventas de Yumar Importaciones.\n\n"
                f"Estoy listo para ayudarte con:\n"
                f"• 📋 Catálogo de productos (20 SKUs)\n"
                f"• 💰 Precios y cotizaciones\n"
                f"• 🚚 Envíos a todo el Perú\n\n"
                f"¿En qué te puedo ayudar hoy, {detected_name}?"
            )
        else:
            return (
                "¡Hola! 😊 Soy ImportBot, el Asistente de Ventas de Yumar Importaciones.\n\n"
                "Estoy listo para ayudarte con:\n"
                "• 📋 Catálogo de productos (20 SKUs)\n"
                "• 💰 Precios y cotizaciones\n"
                "• 🚚 Envíos a todo el Perú\n\n"
                "¿Me dices tu nombre y en qué te puedo ayudar?"
            )

    memory_reply = _handle_memory_question(raw_message, prior_questions)
    if memory_reply is not None:
        return memory_reply

    text = _normalize(raw_message)

    if _has_any(text, ("contrasena", "clave", "tarjeta", "cvv", "cuenta bancaria", "numero de cuenta")):
        return (
            "Por tu seguridad, no compartas contraseñas ni datos bancarios sensibles. "
            "Solo indícame qué producto buscas, cuántas unidades necesitas y tu distrito o ciudad de entrega."
        )

    if _has_any(text, ("reclamo", "devolucion", "devoluciones", "garantia", "garantias", "danado", "roto", "falla")):
        return (
            "Los reclamos, devoluciones, garantías o reportes de productos dañados deben ser "
            "atendidos directamente por un asesor de Yumar Importaciones (ventas@yumarimportaciones.com). "
            "Puedo derivarte con un asesor para revisarlo."
        )

    if _has_any(text, ("mayor", "mayorista", "credito", "descuento especial", "urgente", "pago no identificado")):
        return (
            "Las negociaciones de precios especiales, compras al por mayor, solicitudes de crédito "
            "o pedidos urgentes requieren atención directa de un vendedor. "
            "Puedo derivarte con un asesor para verificarlo."
        )

    if _has_any(text, ("kardex", "ajuste", "conteo fisico", "stock minimo", "registrar entrada", "registrar salida")):
        return (
            "Esa consulta corresponde al control interno de almacén (StockBot – Agente de Inventario). "
            "Como ImportBot, puedo ayudarte con catálogo, precios, envíos y cotizaciones."
        )

    wants_quote = _has_any(text, ("cotizar", "cotizacion", "cotizame", "cotizalo", "proforma", "presupuesto", "cotizaciones", "cuanto seria", "cuanto sale"))
    wants_shipping = _has_any(text, ("envio", "envios", "delivery", "despacho", "tarifa", "flete", "recojo"))
    wants_price_or_stock = _has_any(text, ("precio", "precios", "cuesta", "cuestan", "vale", "valor", "stock", "disponible", "disponibilidad", "hay"))
    wants_catalog = _has_any(text, ("venden", "tenemos", "productos", "producto", "catalogo", "marcas", "modelos", "lista"))

    matches = search_products(raw_message)
    zone = find_shipping_zone(raw_message)
    qty = _extract_quantity(raw_message)

    # Usar contexto previo si es seguimiento de producto/cantidad/zona
    used_context_product = False
    if not matches and state.get("last_product") is not None:
        if wants_quote or qty is not None or (zone is not None and state.get("last_qty") is not None) or _is_contextual_followup(text):
            matches = [state["last_product"]]
            used_context_product = True

    if matches:
        state["last_product"] = matches[0]
    if qty is not None:
        state["last_qty"] = qty
    if zone is not None:
        state["last_zone"] = zone

    effective_qty = qty if qty is not None else (state.get("last_qty") if used_context_product or zone is not None else None)
    effective_zone = zone if zone is not None else (state.get("last_zone") if used_context_product and qty is not None else None)

    # 1. Cotizaciones (o seguimiento de zona sobre una cotización anterior)
    if wants_quote or (used_context_product and (effective_qty is not None or zone is not None)):
        if not matches:
            return (
                "Con gusto preparo tu cotización. Indícame qué producto o SKU del catálogo buscas, "
                "cuántas unidades necesitas y tu distrito o ciudad de entrega.\n\n"
                "Ejemplo: \"Cotizar 5 taladros a Miraflores\" o \"Cotización de 3 reflectores a Arequipa\"."
            )
        product = matches[0]
        if effective_qty is None:
            return (
                f"Tomando en cuenta {product['nombre']} ({product['marca']} {product['modelo']} | SKU: {product['sku']}) "
                f"a {_format_money(product['precio_unitario'])} c/u ({product['stock_disponible']} u. disponibles):\n\n"
                "¿Cuántas unidades necesitas y a qué distrito o ciudad sería el envío?"
            )
        return _build_quote(product, effective_qty, effective_zone)

    # 2. Producto específico encontrado
    if matches:
        if len(matches) == 1 or wants_price_or_stock:
            lines = []
            for p in matches[:5]:
                disp = f"{p['stock_disponible']} u. disponibles" if p["stock_disponible"] > 0 else "Sin stock disponible"
                lines.append(
                    f"- {p['nombre']} ({p['marca']} {p['modelo']} | SKU: {p['sku']})\n"
                    f"  Precio: {_format_money(p['precio_unitario'])} | Stock: {disp}"
                )
            if zone is not None:
                tarifa_txt = "Gratis" if zone["tarifa"] == 0 else _format_money(zone["tarifa"])
                lines.append(f"\nEnvío a {zone['zona']}: {tarifa_txt} ({zone['tiempo_entrega']}).")
            lines.append("\nSi deseas una cotización formal, indícame la cantidad y tu distrito o ciudad.")
            return "\n".join(lines)
        return _format_catalog(matches, f"Productos encontrados en Yumar Importaciones ({len(matches)}):")

    # 3. Envíos
    if wants_shipping or zone is not None:
        if zone is not None:
            tarifa_txt = "Gratis" if zone["tarifa"] == 0 else _format_money(zone["tarifa"])
            extra = f" (envío gratis desde {_format_money(zone['gratis_desde'])})" if zone["gratis_desde"] else ""
            return (
                f"Información de envío para {zone['zona']}:\n"
                f"- Tarifa: {tarifa_txt}{extra}\n"
                f"- Tiempo estimado: {zone['tiempo_entrega']}\n"
                f"- Modalidad: {zone['detalle']}"
            )
        return _format_shipping_table()

    # 4. Cómo comprar / pagos / horarios
    if _has_any(text, ("comprar", "compra", "pedido", "pagar", "pago", "horario", "horarios", "contacto", "direccion")):
        return (
            "Pasos para comprar en Yumar Importaciones:\n"
            "1. Confirmamos el producto, cantidad, precio vigente y disponibilidad.\n"
            "2. Elegimos el envío (Lima/Callao gratis desde S/ 500.00, provincia por agencia o recojo en Av. Argentina 2450, Lima).\n"
            "3. Un asesor valida el pago (transferencia empresarial, depósito verificado o tarjeta).\n\n"
            "Horario de atención: Lunes a Viernes de 08:30 a 18:00 | Sábados de 09:00 a 13:00\n"
            "Contacto oficial: ventas@yumarimportaciones.com"
        )

    # 5. Catálogo completo
    if wants_catalog:
        products = list_all_products()
        return _format_catalog(
            products,
            f"Catálogo vigente de Yumar Importaciones ({len(products)} productos disponibles para consulta):",
        )

    if wants_price_or_stock:
        return (
            "No encontré ese producto confirmado en el catálogo vigente de Yumar Importaciones "
            "(no invento precios ni existencias). Puedes preguntarme por nuestras categorías "
            "(Herramientas, Electrónica, Iluminación, Hogar) o puedo derivarte con un asesor."
        )

    if _has_any(text, ("hola", "buenos", "buenas", "hey", "saludos")):
        return (
            "¡Hola! Soy ImportBot, el asistente virtual de ventas de Yumar Importaciones. "
            "Tengo acceso al catálogo vigente (20 productos), precios en soles, stock disponible, "
            "tarifas de envío, cotizaciones y memoria de nuestra conversación. ¿En qué te ayudo?"
        )

    if _has_any(text, ("ayuda", "puedes hacer", "funciones", "sirves")):
        return (
            "Como ImportBot de Yumar Importaciones puedo:\n"
            "- Mostrar el catálogo de 20 productos con precios vigentes y disponibilidad\n"
            "- Calcular cotizaciones con cantidad y tarifa de envío (recordando el producto que consultaste)\n"
            "- Informar zonas de envío, métodos de pago y pasos para comprar\n"
            "- Recordar tus preguntas anteriores dentro de esta conversación"
        )

    return (
        "No tengo ese dato confirmado en este momento. Puedo derivarte con un asesor para verificarlo.\n"
        "Puedes consultarme: \"¿Qué productos tenemos?\", \"¿Cuánto cuesta el taladro?\", "
        "\"Cotizar 4 cámaras a Miraflores\" o preguntar cuál fue tu primera pregunta."
    )


def _format_stock_report(product: dict, timestamp: str) -> str:
    obs = (
        "Requiere reposición urgente (stock en cero)."
        if product["estado"] == "Sin stock"
        else "Nivel igual o inferior al stock mínimo; planificar reposición."
        if product["estado"] == "Bajo"
        else "Existencia operativa dentro de rango normal."
    )
    return (
        f"Reporte de Inventario – Yumar Importaciones ({timestamp})\n"
        f"Producto: {product['nombre']} ({product['sku']} | {product['marca']} {product['modelo']})\n"
        f"Ubicación: {product['ubicacion']}\n"
        f"Stock registrado: {product['stock_fisico']} u.\n"
        f"Stock reservado: {product['stock_reservado']} u.\n"
        f"Stock disponible: {product['stock_disponible']} u.\n"
        f"Stock mínimo: {product['stock_minimo']} u.\n"
        f"Estado: {product['estado']}\n"
        f"Observación: {obs}\n"
        "El reporte refleja los datos disponibles en el sistema al momento de la consulta."
    )


def _reply_stockbot(raw_message: str, state: dict) -> str:
    """Responde consultas de inventario manteniendo el contexto independiente de StockBot."""
    prior_questions: list[str] = state.setdefault("user_questions", [])

    # Detectar nombre del usuario
    detected_name = _extract_name(raw_message)
    if detected_name:
        state["user_name"] = detected_name

    # Si es solo un saludo, responder con presentación personalizada
    text_norm_greet = _normalize(raw_message)
    is_introduction_s = bool(re.search(r"\bme llamo\b|\bmi nombre es\b|\bme dicen\b|\bme llaman\b", text_norm_greet))
    is_just_greeting = _has_any(text_norm_greet, ("hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "saludos", "hey")) and len(raw_message.strip().split()) <= 6
    no_query_s = not _has_any(text_norm_greet, ("producto", "precio", "envio", "stock", "cotiz", "catalogo", "cuanto", "sku", "inventario"))

    if (is_introduction_s or is_just_greeting) and no_query_s:
        if detected_name:
            return (
                f"¡Hola, {detected_name}! 😊 Mucho gusto. Soy StockBot, el Agente de Inventario de Yumar Importaciones.\n\n"
                f"Estoy listo para ayudarte con:\n"
                f"• 📦 Consultas de stock disponible\n"
                f"• 🔍 Búsqueda por SKU o producto\n"
                f"• ⚠️ Alertas de stock bajo\n\n"
                f"¿En qué te puedo ayudar hoy, {detected_name}?"
            )
        else:
            return (
                "¡Hola! 😊 Soy StockBot, el Agente de Inventario de Yumar Importaciones.\n\n"
                "Estoy listo para ayudarte con:\n"
                "• 📦 Consultas de stock disponible\n"
                "• 🔍 Búsqueda por SKU o producto\n"
                "• ⚠️ Alertas de stock bajo\n\n"
                "¿Me dices tu nombre y en qué te puedo ayudar?"
            )

    memory_reply = _handle_memory_question(raw_message, prior_questions)
    if memory_reply is not None:
        return memory_reply

    text = _normalize(raw_message)
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    if _has_any(text, ("entrada", "ingreso")) and _has_any(text, ("registro", "registrar", "como", "hago")):
        return (
            "Se debe identificar el producto, la cantidad recibida, la fecha, el documento de compra "
            "y el responsable. El registro debe realizarlo una persona autorizada o un sistema habilitado.\n"
            "Importante: StockBot opera en solo lectura y no registra entradas por cuenta propia."
        )

    if _has_any(text, ("salida", "retirar", "retiro")) and _has_any(text, ("registro", "registrar", "como", "hago")):
        return (
            "Se debe identificar el producto, la cantidad retirada, el motivo y el documento relacionado. "
            "Verifica la autorización antes de confirmar el movimiento.\n"
            "Importante: StockBot opera en solo lectura y no registra salidas ni elimina productos."
        )

    if _has_any(text, ("no coincide", "diferencia", "descuadre", "conteo", "inconsistente", "contradictorio")):
        return (
            "No realices un ajuste sin revisión. Compara el conteo físico con los movimientos recientes "
            "y solicita validación al responsable de almacén.\n"
            "Nota: Las diferencias entre conteo físico y sistema deben derivarse a la persona responsable."
        )

    if _has_any(text, ("ajuste", "perdida", "dano", "vencido", "autorizar", "valorizacion", "contable")):
        return (
            "Ese caso debe derivarse a una persona responsable de Yumar Importaciones "
            "(aplica para ajustes de inventario, pérdidas, daños, productos vencidos, dudas contables "
            "o autorización de compras y reposiciones)."
        )

    if _has_any(text, ("stock disponible", "reservado", "fisico")) and _has_any(text, ("significa", "diferencia", "que es")):
        return (
            "El stock disponible es la cantidad que puede utilizarse o venderse, descontando las unidades "
            "reservadas del stock físico registrado (Stock disponible = Stock registrado - Stock reservado)."
        )

    if _has_any(text, ("agotarse", "stock bajo", "reposicion", "reponer", "alerta", "sin stock")) or (
        "minimo" in text and not _is_contextual_followup(text) and not search_products(raw_message)
    ):
        low = list_low_stock_products()
        if not low:
            return f"Consulta realizada el {now_str}: no hay productos por debajo del stock mínimo."
        lines = [f"Alertas de stock bajo / sin stock en Yumar Importaciones ({now_str}):"]
        for p in low:
            lines.append(
                f"- {p['sku']} | {p['nombre']} — Disponible: {p['stock_disponible']} u. "
                f"(Físico: {p['stock_fisico']}, Reservado: {p['stock_reservado']}, Mínimo: {p['stock_minimo']}) "
                f"| Estado: {p['estado']} | Ubicación: {p['ubicacion']}"
            )
        lines.append("\nNota: StockBot apoya la planificación de reposición sin emitir órdenes de compra por cuenta propia.")
        return "\n".join(lines)

    if _has_any(text, ("envio", "envios", "cotizar", "cotizacion", "tarifa")):
        return (
            "Las cotizaciones y tarifas de envío corresponden al área comercial (ImportBot – Asistente de Ventas). "
            "Como StockBot, puedo informarte existencias, reservas, ubicaciones y alertas de reposición."
        )

    matches = search_products(raw_message)
    if not matches and state.get("last_product") is not None and (
        _is_contextual_followup(text) or _has_any(text, ("ubicacion", "donde", "minimo", "reservado", "reporte", "estado"))
    ):
        matches = [state["last_product"]]

    if matches:
        state["last_product"] = matches[0]
        if len(matches) == 1:
            return _format_stock_report(matches[0], now_str)
        lines = [f"Coincidencias de inventario en Yumar Importaciones ({now_str}):"]
        for p in matches[:8]:
            lines.append(
                f"- {p['sku']} | {p['nombre']} | Físico: {p['stock_fisico']} | "
                f"Reservado: {p['stock_reservado']} | Disponible: {p['stock_disponible']} | "
                f"Mínimo: {p['stock_minimo']} | Estado: {p['estado']} | {p['ubicacion']}"
            )
        lines.append("\nEl reporte refleja los datos disponibles en el sistema al momento de la consulta.")
        return "\n".join(lines)

    if _has_any(text, ("reporte", "resumen", "inventario", "productos", "tenemos", "catalogo", "lista", "todo", "existencias", "stock")):
        products = list_all_products()
        total_fisico = sum(p["stock_fisico"] for p in products)
        total_res = sum(p["stock_reservado"] for p in products)
        total_disp = sum(p["stock_disponible"] for p in products)
        low_count = sum(1 for p in products if p["estado"] in ("Bajo", "Sin stock"))

        lines = [
            f"Resumen general de inventario – Yumar Importaciones ({now_str})",
            f"Total SKUs: {len(products)} | Físico: {total_fisico} u. | Reservado: {total_res} u. | Disponible: {total_disp} u. | Alertas (Bajo/Sin stock): {low_count}",
        ]
        for p in products:
            lines.append(
                f"- {p['sku']} | {p['nombre']} | Disp: {p['stock_disponible']} u. (Mín: {p['stock_minimo']}) | {p['estado']} | {p['ubicacion']}"
            )
        lines.append("\nEl reporte refleja los datos disponibles en el sistema al momento de la consulta.")
        return "\n".join(lines)

    if _has_any(text, ("hola", "buenos", "buenas", "hey", "saludos")):
        return (
            f"¡Hola! Soy StockBot, el asistente virtual de inventario de Yumar Importaciones ({now_str}). "
            "Tengo acceso de solo lectura a los 20 SKUs en almacén y memoria de nuestra conversación. "
            "Puedes pedirme un resumen de inventario, productos por agotarse o consultar un producto/SKU."
        )

    if _has_any(text, ("ayuda", "funciones", "puedes hacer", "sirves")):
        return (
            "Como StockBot de Yumar Importaciones puedo:\n"
            "- Consultar existencias físicas, reservadas, disponibles, mínimo y ubicación por nombre, SKU o categoría\n"
            "- Detectar alertas de productos con stock bajo o sin stock\n"
            "- Preparar reportes de inventario y explicar entradas, salidas o discrepancias\n"
            "- Recordar tus preguntas anteriores dentro de esta conversación"
        )

    return (
        f"No encontré ese producto o registro en el inventario actual de Yumar Importaciones ({now_str}). "
        "No invento cantidades, códigos ni movimientos; indícame el nombre, categoría o SKU (ej. YUM-HER-001) "
        "o pide un resumen general de inventario."
    )


def get_local_reply(agent_key: str, message: str, state: dict | None = None) -> str:
    """Devuelve la respuesta local conservando historial independiente por conversación."""
    conv_state = state if state is not None else {}
    if agent_key == "agente1":
        reply = _reply_importbot(message, conv_state)
    elif agent_key == "agente2":
        reply = _reply_stockbot(message, conv_state)
    else:
        return "Agente no válido"

    conv_state.setdefault("user_questions", []).append(message)
    return reply
