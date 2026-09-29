from bs4 import BeautifulSoup

def extract_starlink_consumption(html_path):
    with open(html_path, 'r', encoding='utf-8') as f:
        soup = BeautifulSoup(f.read(), 'html.parser')
    
    # Looking for gauge-center
    gauge = soup.find('div', class_='gauge-center')
    if gauge:
        consumido = gauge.find('span', class_='consumido')
        unidad = gauge.find('span', class_='unidad')
        limite = gauge.find('span', class_='limite')
        
        consumo_val = consumido.get_text(strip=True) if consumido else "0"
        unidad_text = unidad.get_text(strip=True) if unidad else "GB"
        limite_text = limite.get_text(strip=True) if limite else ""
        
        # also we can extract from limite: "de 438 GB" -> "438"
        import re
        m = re.search(r'\d+', limite_text)
        total_val = m.group(0) if m else "0"
        
        return {
            'consumo': float(consumo_val.replace(',', '.')),
            'unidad': unidad_text,
            'total': float(total_val),
        }
    return None

print(extract_starlink_consumption('/home/bvodev/DESARROLLO/Mis Servicios.html'))
