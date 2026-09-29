from bs4 import BeautifulSoup

with open('/home/bvodev/DESARROLLO/Mis Servicios.html', 'r', encoding='utf-8') as f:
    soup = BeautifulSoup(f.read(), 'html.parser')

print("=== Looking for GB ===")
for elem in soup.find_all(string=lambda t: t and 'GB' in t):
    print("Found 'GB' in:", elem.strip())
    parent = elem.parent
    for _ in range(3): # print up to 3 levels of parents
        if parent:
            print("  Parent tag:", parent.name, "class:", parent.get('class'))
            print("  Parent text:", parent.get_text(strip=True)[:100])
            parent = parent.parent
