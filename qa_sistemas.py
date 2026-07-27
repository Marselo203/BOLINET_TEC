import os
import django
import sys
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin

# Add SISTEMAS to sys.path
sys.path.append(os.path.join(os.path.dirname(__file__), 'SISTEMAS'))

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from django.urls import get_resolver, reverse
from django.urls.exceptions import NoReverseMatch

User = get_user_model()

def get_all_urls():
    urls = []
    resolver = get_resolver()
    
    def extract_urls(patterns, prefix=''):
        for pattern in patterns:
            if hasattr(pattern, 'url_patterns'):
                extract_urls(pattern.url_patterns, prefix + str(pattern.pattern))
            else:
                url = prefix + str(pattern.pattern)
                # Filter out generic admin and API if we only want to test the app itself
                # But let's test SISTEMAS and some other main apps
                if hasattr(pattern, 'name') and pattern.name:
                    urls.append((url, pattern.name))
    
    extract_urls(resolver.url_patterns)
    return urls

def run_qa_test():
    print("="*50)
    print(" INICIANDO TEST DE QA - MÓDULOS DEL SISTEMA")
    print("="*50)

    # 1. Crear un usuario de prueba (Superusuario para tener todos los permisos)
    username = 'qa_tester_bot'
    password = 'qa_password_123'
    
    try:
        user = User.objects.get(username=username)
        user.is_superuser = True
        user.is_staff = True
        user.set_password(password)
        user.save()
    except User.DoesNotExist:
        user = User.objects.create_superuser(username=username, email='qa@bolinet.com', password=password)
    
    client = Client()
    client.login(username=username, password=password)

    all_url_patterns = get_all_urls()
    
    # Vamos a recopilar todas las URLs sin variables complejas para probarlas primero
    testable_urls = []
    for pattern, name in all_url_patterns:
        try:
            # Intentar resolver sin argumentos
            url = reverse(name)
            testable_urls.append(url)
        except NoReverseMatch:
            pass

    print(f"\nSe encontraron {len(testable_urls)} URLs estáticas comprobables directamente.")

    visited_urls = set()
    links_to_visit = set(testable_urls)
    
    # Agregamos las páginas principales del módulo SISTEMAS manualmente si tienen variables
    # (El spider las encontrará de todas formas si hay enlaces a ellas)
    
    errors = []
    broken_links = []
    
    print("\n[1] PING A TODAS LAS URLs REGISTRADAS (Superusuario)")
    for url in list(links_to_visit):
        if url in visited_urls:
            continue
            
        # Solo probar URLs que no sean de admin puro o media/static
        if url.startswith('/admin/') or url.startswith('/media/') or url.startswith('/static/'):
            continue
            
        visited_urls.add(url)
        
        try:
            response = client.get(url)
            status = response.status_code
            
            if status >= 400:
                print(f"❌ ERROR {status} en URL directa: {url}")
                errors.append({"url": url, "status": status, "source": "Direct URL config"})
            else:
                # Si es 200/302, vamos a extraer los enlaces para el spider
                if status == 200 and 'text/html' in response.get('Content-Type', ''):
                    html_content = response.content.decode('utf-8', errors='ignore')
                    soup = BeautifulSoup(html_content, 'html.parser')
                    
                    # Buscar todos los enlaces <a>
                    for a_tag in soup.find_all('a', href=True):
                        href = a_tag['href']
                        # Ignorar enlaces externos, anclas o javascript
                        if href.startswith('#') or href.startswith('javascript:') or href.startswith('http'):
                            continue
                            
                        # Limpiar href
                        parsed_href = urlparse(href).path
                        if parsed_href and not parsed_href.startswith('/admin/'):
                            if parsed_href not in visited_urls and parsed_href not in links_to_visit:
                                links_to_visit.add(parsed_href)
                                
                    # Buscar botones de formularios (action)
                    for form in soup.find_all('form', action=True):
                        action = form['action']
                        if action.startswith('#') or action.startswith('javascript:') or action.startswith('http'):
                            continue
                        parsed_action = urlparse(action).path
                        if parsed_action and not parsed_action.startswith('/admin/'):
                            if parsed_action not in visited_urls and parsed_action not in links_to_visit:
                                links_to_visit.add(parsed_action)
                                
        except Exception as e:
            print(f"❌ EXCEPCIÓN en {url}: {str(e)}")
            errors.append({"url": url, "status": "Exception", "source": "Direct URL config", "error": str(e)})

    print("\n[2] SPIDER: PROBANDO ENLACES Y BOTONES ENCONTRADOS EN LAS VISTAS HTML")
    # Probar todos los enlaces descubiertos
    discovered = links_to_visit - visited_urls
    print(f"Se descubrieron {len(discovered)} enlaces adicionales en el HTML.")
    
    for url in list(discovered):
        if url in visited_urls:
            continue
            
        visited_urls.add(url)
        
        try:
            response = client.get(url)
            status = response.status_code
            
            if status >= 400:
                print(f"❌ ERROR {status} (Enlace roto/Botón inválido): {url}")
                broken_links.append({"url": url, "status": status})
        except Exception as e:
            print(f"❌ EXCEPCIÓN en enlace descubierto {url}: {str(e)}")
            broken_links.append({"url": url, "status": "Exception", "error": str(e)})

    print("\n" + "="*50)
    print(" RESUMEN DEL TEST DE QA")
    print("="*50)
    print(f"Total de URLs y enlaces únicos analizados: {len(visited_urls)}")
    
    if not errors and not broken_links:
        print("✅ ¡EXCELENTE! No se encontraron errores HTTP 400/500 ni enlaces rotos.")
    else:
        if errors:
            print(f"\n⚠️ SE ENCONTRARON {len(errors)} VISTAS CON ERRORES:")
            for err in errors:
                print(f"  - {err['url']} -> Código: {err['status']}")
                
        if broken_links:
            print(f"\n⚠️ SE ENCONTRARON {len(broken_links)} ENLACES ROTOS EN EL HTML:")
            for link in broken_links:
                print(f"  - {link['url']} -> Código: {link['status']}")
                
    # Limpiar el usuario
    try:
        user = User.objects.get(username=username)
        user.delete()
    except:
        pass

if __name__ == '__main__':
    run_qa_test()
