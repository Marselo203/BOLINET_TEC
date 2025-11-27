#!/usr/bin/env python3
import os
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image, ImageDraw

def construir_payload(nombre, ip, ubicacion, usuario, contrasena,descripcion):
    """Crea el texto a codificar dentro del QR."""
    lines = [
        f"Nombre: {nombre}",
        f"IP: {ip}",
        f"Ubicación: {ubicacion}",
        f"Usuario: {usuario}",
        f"Contraseña: {contrasena}",
        f"Descripcion: {descripcion}"
    ]
    return "\n".join(lines)

def generar_qr_con_logo(payload, nombre, ip, logo_path="Bolivisión2025.png",
                        output_dir="qrs_generados", qr_box_size=10,
                        qr_border=4, logo_size_ratio=0.50):
    """
    Genera un QR con un 'card' blanco redondeado y el logo completo encima,
    centrado, sin recortar la imagen del logo.
    """
    # Crear carpeta si no existe
    os.makedirs(output_dir, exist_ok=True)

    # Nombre del archivo final
    safe_nombre = nombre.replace(" ", "_")
    safe_ip = ip.replace(".", "_")
    output_path = os.path.join(output_dir, f"QR_{safe_nombre}_{safe_ip}.png")

    # Crear el QR con alta corrección de errores
    qr = qrcode.QRCode(
        error_correction=ERROR_CORRECT_H,
        box_size=qr_box_size,
        border=qr_border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGBA")

    # Agregar logo sobre tarjeta blanca redondeada (sin recortar el logo)
    if os.path.isfile(logo_path):
        logo = Image.open(logo_path).convert("RGBA")

        qr_width, qr_height = qr_img.size
        # Tamaño máximo del "card" (ancho) como % del QR
        card_max_w = int(qr_width * logo_size_ratio)

        # Padding interno para la tarjeta
        pad = max(6, int(card_max_w * 0.18))

        # Ajustar logo para que quepa COMPLETO dentro del card con padding
        target_logo_w = max(1, card_max_w - 2 * pad)
        scale = min(1.0, target_logo_w / float(logo.width))
        new_size = (max(1, int(logo.width * scale)), max(1, int(logo.height * scale)))
        logo = logo.resize(new_size, Image.LANCZOS)

        # Dimensiones de la tarjeta blanca
        card_size = (logo.width + 1 * pad, logo.height + 1 * pad)

        # Crear máscara redondeada PARA LA TARJETA (no para el logo)
        radius = max(8, int(min(card_size) * 0.20))
        mask = Image.new("L", card_size, 0)
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([0, 0, card_size[0], card_size[1]], radius=radius, fill=255)

        # Tarjeta blanca con esquinas redondeadas
        card = Image.new("RGBA", card_size, (255, 255, 255, 255))
        card_rgba = Image.new("RGBA", card_size, (0, 0, 0, 0))
        card_rgba.paste(card, (0, 0), mask)

        # Pegar el logo COMPLETO centrado sobre la tarjeta (sin máscara en el logo)
        logo_pos = ((card_size[0] - logo.width) // 2, (card_size[1] - logo.height) // 2)
        card_rgba.paste(logo, logo_pos, logo)

        # Colocar el conjunto (tarjeta + logo) centrado en el QR
        pos = ((qr_width - card_size[0]) // 2, (qr_height - card_size[1]) // 2)
        qr_img.paste(card_rgba, pos, card_rgba)
    else:
        print(f"[Advertencia] No se encontró el logo: {logo_path}")

    # Guardar resultado
    qr_img.save(output_path)
    print(f"QR generado: {output_path}")
    return output_path

# ====== MODO INTERACTIVO ======
if __name__ == "__main__":
    print("=== Generador de QR Bolivisión 2025 ===\n")

    # Solicitando los datos al usuario
    nombre = input("Nombre: ").strip()
    ip = input("IP: ").strip()
    ubicacion = input("Ubicación: ").strip()
    usuario = input("Usuario: ").strip()
    contrasena = input("Contraseña: ").strip()
    descripcion= input("Descripción: ").strip()
    # Crear el contenido para el QR
    payload = construir_payload(nombre, ip, ubicacion, usuario, contrasena,descripcion)

    # Generar el QR con el logo
    generar_qr_con_logo(payload, nombre, ip)
