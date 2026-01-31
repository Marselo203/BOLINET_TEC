# telegram_diagnostic.py
import requests
import json

# Tu bot token
# Tu bot token
import os
BOT_TOKEN = os.environ.get("TG_BOT_TOKEN", "8577015564:AAGuXjaXUy2ul8xSpBxzs2_PCDhhp98YHcs")

def get_bot_info():
    """Obtiene información del bot"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getMe"
    response = requests.get(url)
    if response.status_code == 200:
        bot_info = response.json()
        print("🤖 INFORMACIÓN DEL BOT:")
        print(f"   Nombre: {bot_info['result']['first_name']}")
        print(f"   Username: @{bot_info['result']['username']}")
        print(f"   ID: {bot_info['result']['id']}")
        return True
    else:
        print(f"❌ Error accediendo al bot: {response.text}")
        return False

def get_updates():
    """Obtiene los últimos mensajes para encontrar el Chat ID"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
    response = requests.get(url)
    
    if response.status_code == 200:
        updates = response.json()
        print("\n📨 MENSAJES RECIBIDOS (para obtener Chat ID):")
        print("=" * 50)
        
        if not updates['result']:
            print("   No hay mensajes recientes.")
            print("   ⚠️  Envía un mensaje a tu bot y ejecuta este script nuevamente")
            return None
        
        for update in updates['result']:
            if 'message' in update:
                msg = update['message']
                chat = msg['chat']
                print(f"   💬 Mensaje: '{msg.get('text', 'Sin texto')}'")
                print(f"   👤 De: {chat.get('first_name', '')} {chat.get('last_name', '')}")
                print(f"   🆔 Chat ID: {chat['id']}")
                print(f"   📝 Tipo de chat: {chat['type']}")
                print("   " + "-" * 40)
        
        # Devolver el último Chat ID encontrado
        last_update = updates['result'][-1]
        return last_update['message']['chat']['id']
    else:
        print(f"❌ Error obteniendo updates: {response.text}")
        return None

def test_chat_id(chat_id):
    """Prueba un Chat ID específico"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": "🧪 Mensaje de prueba - Si ves esto, el Chat ID es correcto!",
        "parse_mode": "HTML"
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        print(f"\n✅ Chat ID {chat_id} ES CORRECTO!")
        print("   El mensaje de prueba fue enviado exitosamente")
        return True
    else:
        print(f"\n❌ Chat ID {chat_id} es incorrecto")
        print(f"   Error: {response.text}")
        return False

if __name__ == "__main__":
    print("🔧 DIAGNÓSTICO DE TELEGRAM BOT")
    print("=" * 60)
    
    # Paso 1: Verificar que el bot existe
    if not get_bot_info():
        exit(1)
    
    # Paso 2: Obtener updates para encontrar Chat IDs
    correct_chat_id = get_updates()
    
    # Paso 3: Probar el Chat ID actual
    print(f"\n🧪 PROBANDO CHAT ID ACTUAL: 8431910495")
    test_chat_id(8431910495)
    
    # Paso 4: Si encontramos un Chat ID en los updates, probarlo
    if correct_chat_id:
        print(f"\n🧪 PROBANDO CHAT ID ENCONTRADO: {correct_chat_id}")
        test_chat_id(correct_chat_id)
    
    print("\n" + "=" * 60)
    print("📝 INSTRUCCIONES:")
    print("1. Busca tu bot en Telegram: @(BolivisionBot)")
    print("2. Envía cualquier mensaje al bot")
    print("3. Ejecuta este script nuevamente")
    print("4. Usa el Chat ID que aparezca en los resultados")