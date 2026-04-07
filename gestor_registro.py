import xml.etree.ElementTree as ET
import requests
from requests.auth import HTTPBasicAuth
import urllib.parse

def descargar_lista_camaras(url, usuario, clave):
    print(f"📡 Conectando al servidor en segundo plano: {url}...")
    try:
        response = requests.get(url, auth=HTTPBasicAuth(usuario, clave), timeout=10)
        response.raise_for_status() # Lanza excepción si la petición web falla (ej. error 500 o 401)
        return response.text
    except Exception as e:
        print(f"❌ Error al conectar con el servidor: {e}")
        return None

def generar_rutas_rtsp(ip, modelo=""):
    """Genera las combinaciones posibles de rutas RTSP según el modelo y credenciales."""
    claves_locales = ["hw7J4wrc*SN6", "gda.adm123", "admin123", "Rvk*1508"]
    usuarios_locales = ["admin", "root"]
    rutas_rtsp = []
    
    modelo_lower = modelo.lower()

    for u in usuarios_locales:
        for c in claves_locales:
            c_enc = urllib.parse.quote(c) # Convierte caracteres como '*' a formato URL
            
            if "hikvision" in modelo_lower:
                rutas_rtsp.append(f"rtsp://{u}:{c_enc}@{ip}:554/Streaming/Channels/101")
            elif "dahua" in modelo_lower:
                rutas_rtsp.append(f"rtsp://{u}:{c_enc}@{ip}:554/cam/realmonitor?channel=1&subtype=0")
            else:
                if not modelo_lower:
                    # Alternativas base cuando la marca es desconocida
                    rutas_rtsp.append(f"rtsp://{u}:{c_enc}@{ip}:554/Streaming/Channels/101")
                    rutas_rtsp.append(f"rtsp://{u}:{c_enc}@{ip}:554/cam/realmonitor?channel=1&subtype=0")
                rutas_rtsp.append(f"rtsp://{u}:{c_enc}@{ip}:554/onvif1")
                
    return rutas_rtsp

def interpretar_camaras(xml_data):
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        print("❌ Error: El formato devuelto por el servidor no es un XML válido.")
        return []

    camaras_activas = []
    
    # Navegar hasta la lista de cámaras en el esquema devuelto
    cameras_node = root.find(".//Cameras")
    if cameras_node is None:
        print("❌ No se encontró la etiqueta <Cameras> en la respuesta del servidor.")
        return []

    for camera in cameras_node.findall("Camera"):
        nombre = camera.findtext("Name", default="Desconocida")
        activa = camera.findtext("Active", default="FALSE")
        modelo = camera.findtext("Model", default="")
        ip = camera.findtext("ConnectionAddress", default="")
        
        # Filtramos para no agregar a la tabla cámaras que están desactivadas
        if activa.upper() == "TRUE" and ip:
            rutas_rtsp = generar_rutas_rtsp(ip, modelo)
            
            camaras_activas.append({
                "Nombre": nombre,
                "Marca": modelo,
                "IP": ip,
                "RTSP_List": rutas_rtsp
            })

    return camaras_activas

def main():
    print("Módulo de Gestión de Regisrtro configurado correctamente.")

if __name__ == "__main__":
    main()
