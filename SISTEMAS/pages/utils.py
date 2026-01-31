import os
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw
import io
from django.conf import settings

def construir_payload(campos):
    """
    campos: lista de diccionarios/tuplas (nombre, valor)
    Devuelve el texto a codificar dentro del QR.
    """
    lines = []
    # Handle list of dicts or list of tuples
    for item in campos:
        if isinstance(item, dict):
            k = item.get("name", "")
            v = item.get("value", "")
        else:
            k, v = item
            
        k = (k or "").strip()
        v = (v or "").strip()
        if k == "":
            continue
        lines.append(f"{k}: {v}")
    return "\n".join(lines)

def generar_qr_imagen(payload, logo_path=None):
    """
    Genera un QR con un 'card' blanco redondeado y el logo completo encima,
    centrado, sin recortar la imagen del logo.
    Retorna un objeto PIL.Image.
    """

    qr_box_size = 100
    qr_border = 1

    # ✅ Card (logo+redondeo) SIEMPRE ocupa el 40% del lado del QR
    logo_size_ratio = 0.30

    # Ajustes finos
    pad_ratio = 0.12       # padding interno relativo al tamaño del card
    radius_ratio = 0.22    # redondeo relativo al tamaño del card

    # Crear el QR con alta corrección de errores
    qr = qrcode.QRCode(
        error_correction=ERROR_CORRECT_H,
        box_size=qr_box_size,
        border=qr_border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGBA")

    if logo_path and os.path.isfile(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA")

            qr_w, qr_h = qr_img.size
            qr_side = min(qr_w, qr_h)

            # ✅ Card cuadrado fijo según ratio del QR
            card_side = max(1, int(qr_side * float(logo_size_ratio)))
            card_size = (card_side, card_side)

            # Padding interno
            pad = max(6, int(card_side * float(pad_ratio)))

            # Escalar logo para que quepa completo dentro del card (sin recorte)
            max_logo_w = max(1, card_side - 2 * pad)
            max_logo_h = max(1, card_side - 2 * pad)

            scale = min(max_logo_w / logo.width, max_logo_h / logo.height)
            new_size = (max(1, int(logo.width * scale)), max(1, int(logo.height * scale)))
            logo = logo.resize(new_size, Image.LANCZOS)

            # Máscara redondeada (solo para el card)
            radius = max(8, int(card_side * float(radius_ratio)))
            mask = Image.new("L", card_size, 0)
            draw = ImageDraw.Draw(mask)
            draw.rounded_rectangle([0, 0, card_side, card_side], radius=radius, fill=255)

            # Card blanco redondeado
            card = Image.new("RGBA", card_size, (255, 255, 255, 255))
            card_rgba = Image.new("RGBA", card_size, (0, 0, 0, 0))
            card_rgba.paste(card, (0, 0), mask)

            # Logo centrado sobre el card (sin recortar)
            logo_pos = ((card_side - logo.width) // 2, (card_side - logo.height) // 2)
            card_rgba.paste(logo, logo_pos, logo)

            # Pegar card+logo centrado en el QR
            pos = ((qr_w - card_side) // 2, (qr_h - card_side) // 2)
            qr_img.paste(card_rgba, pos, card_rgba)

        except Exception as e:
            print(f"Error al procesar logo: {e}")

    return qr_img