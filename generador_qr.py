#!/usr/bin/env python3
import os
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw

def construir_payload(campos):
    """
    campos: lista de tuplas (nombre_campo, valor)
    Devuelve el texto a codificar dentro del QR.
    """
    lines = []
    for k, v in campos:
        k = (k or "").strip()
        v = (v or "").strip()
        if k == "":
            continue
        lines.append(f"{k}: {v}")
    return "\n".join(lines)

def _buscar_valor(campos, clave):
    """Busca un campo por nombre (case-insensitive) y devuelve su valor o None."""
    clave = clave.strip().lower()
    for k, v in campos:
        if (k or "").strip().lower() == clave:
            return (v or "").strip()
    return None

def generar_qr_con_logo(payload, nombre, ip, logo_path="Bolivisión2025.png",
                        output_dir="SISTEMAS/qrs_generados", qr_box_size=100,
                        qr_border=1, logo_size_ratio=0.40,
                        pad_ratio=0.12, radius_ratio=0.22):
    """
    QR + card blanco redondeado + logo completo.
    El card (y el conjunto visual central) ocupa SIEMPRE logo_size_ratio (ej 0.40) del lado del QR.
    """
    os.makedirs(output_dir, exist_ok=True)

    safe_nombre = (nombre or "SIN_NOMBRE").replace(" ", "_")
    safe_ip = (ip or "SIN_IP").replace(".", "_").replace(" ", "_")
    output_path = os.path.join(output_dir, f"QR_{safe_nombre}_{safe_ip}.png")

    qr = qrcode.QRCode(
        error_correction=ERROR_CORRECT_H,
        box_size=qr_box_size,
        border=qr_border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGBA")

    if os.path.isfile(logo_path):
        logo = Image.open(logo_path).convert("RGBA")

        qr_w, qr_h = qr_img.size
        qr_side = min(qr_w, qr_h)

        # ✅ Card SIEMPRE = 40% del lado del QR (o el ratio que definas)
        card_side = max(1, int(qr_side * float(logo_size_ratio)))
        card_size = (card_side, card_side)

        # Padding interno dentro del card
        pad = max(6, int(card_side * float(pad_ratio)))

        # Escalar logo para que QUEPA completo dentro del card (sin recorte)
        max_logo_w = max(1, card_side - 2 * pad)
        max_logo_h = max(1, card_side - 2 * pad)
        scale = min(max_logo_w / logo.width, max_logo_h / logo.height)

        new_size = (max(1, int(logo.width * scale)), max(1, int(logo.height * scale)))
        logo = logo.resize(new_size, Image.LANCZOS)

        # Crear máscara redondeada para el card
        radius = max(8, int(card_side * float(radius_ratio)))
        mask = Image.new("L", card_size, 0)
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([0, 0, card_side, card_side], radius=radius, fill=255)

        # Card blanco redondeado
        card = Image.new("RGBA", card_size, (255, 255, 255, 255))
        card_rgba = Image.new("RGBA", card_size, (0, 0, 0, 0))
        card_rgba.paste(card, (0, 0), mask)

        # Pegar logo centrado dentro del card (sin recortar)
        logo_pos = ((card_side - logo.width) // 2, (card_side - logo.height) // 2)
        card_rgba.paste(logo, logo_pos, logo)

        # Pegar el conjunto centrado en el QR
        pos = ((qr_w - card_side) // 2, (qr_h - card_side) // 2)
        qr_img.paste(card_rgba, pos, card_rgba)

    else:
        print(f"[Advertencia] No se encontró el logo: {logo_path}")

    qr_img.save(output_path)
    print(f"QR generado: {output_path}")
    return output_path


# ====== MODO INTERACTIVO DINÁMICO ======
if __name__ == "__main__":
    print("=== Generador de QR Bolivisión 2025 (Campos dinámicos) ===\n")
    print("Vas a agregar campos uno por uno.")
    print("Para terminar, escribe FIN como nombre de campo (o deja vacío).")
    print("Ejemplo: Campo=Nombre, Valor=Router Estudio 1\n")

    campos = []

    while True:
        campo = input("Nombre del campo (o FIN): ").strip()
        if campo == "" or campo.lower() == "fin":
            break
        valor = input(f"Valor para '{campo}': ").strip()
        campos.append((campo, valor))
        print("✅ Campo agregado.\n")

    if not campos:
        print("No agregaste ningún campo. Saliendo.")
        raise SystemExit(0)

    # Para nombrar el archivo: intentamos usar campos 'Nombre' e 'IP'
    nombre = _buscar_valor(campos, "Nombre")
    ip = _buscar_valor(campos, "IP")

    # Si no existen, los pedimos SOLO para el nombre del archivo (no afecta el payload)
    if not nombre:
        nombre = input("No encontré el campo 'Nombre'. Escribe un Nombre para el archivo: ").strip() or "SIN_NOMBRE"
    if not ip:
        ip = input("No encontré el campo 'IP'. Escribe una IP para el archivo: ").strip() or "SIN_IP"

    # Logo (opcional mantener default)
    logo_path = input("Ruta del logo (Enter para usar 'Bolivisión2025.png'): ").strip() or "Bolivisión2025.png"

    # Output dir (opcional)
    output_dir = input("Carpeta de salida (Enter para 'SISTEMAS/qrs_generados'): ").strip() or "SISTEMAS/qrs_generados"

    payload = construir_payload(campos)
    generar_qr_con_logo(payload, nombre, ip, logo_path=logo_path, output_dir=output_dir)
