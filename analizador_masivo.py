import concurrent.futures
import time
from datetime import datetime
import os

import blur_detector
import gestor_registro
import scene_detector

# ========== CONFIGURACIÓN ==========
MAX_CAMARAS_SIMULTANEAS = 5    
DURACION_ANALISIS = 5          
UMBRAL_GLOBAL = 3000           
USUARIO_SRV = "admin"
CLAVE_SRV = "Rvk*1508"

SERVIDORES = [
    "http://10.10.10.10:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.2:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.3:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.4:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.5:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.6:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.7:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.8:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.9:8601/Interface/Cameras/GetCameras",
    "http://10.10.10.12:8601/Interface/Cameras/GetCameras",
    "http://172.20.231.5:8601/Interface/Cameras/GetCameras",
    "http://192.168.100.28:8601/Interface/Cameras/GetCameras",
    "http://192.168.105.10:8601/Interface/Cameras/GetCameras"
]
# ===================================

def procesar_camara(camara, umbral_global):
    listado_rtsp = camara.get('RTSP_List', [])
    if not listado_rtsp:
        listado_rtsp = gestor_registro.generar_rutas_rtsp(camara['IP'], camara.get('Marca', ''))

    print(f"[*] Evaluando: {camara['Nombre']} ({camara['IP']})")
    
    try:
        es_borrosa, ruta_foto = blur_detector.check_camera_blur(
            listado_rtsp, 
            umbral_global, 
            automatico=True, 
            duracion=DURACION_ANALISIS
        )
        
        status = "DESENFOCADA 🚨" if es_borrosa else "OK ✅"
        
        return {
            "Nombre": camara.get("Nombre", "Desconocida"),
            "Marca": camara.get("Marca", ""),
            "IP": camara.get("IP", ""),
            "Estado": status,
            "Foto": ruta_foto
        }
    except Exception as e:
        return {
            "Nombre": camara.get("Nombre", "Desconocida"),
            "Marca": camara.get("Marca", ""),
            "IP": camara.get("IP", ""),
            "Estado": f"OFFLINE / ERROR RED ❌",
            "Foto": None
        }

def generar_reporte_html(resultados):
    fecha_hoy = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    
    html = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <title>Reporte de Desenfoque de Cámaras</title>
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 40px; background-color: #f5f7fa; color: #333; }}
            h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
            table {{ border-collapse: collapse; width: 100%; margin-top: 20px; background-color: #fff; box-shadow: 0 1px 3px rgba(0,0,0,0.2); }}
            th, td {{ padding: 15px; text-align: left; border-bottom: 1px solid #ddd; }}
            th {{ background-color: #34495e; color: #fff; }}
            tr:hover {{ background-color: #f1f1f1; }}
            .status-ok {{ color: #27ae60; font-weight: bold; }}
            .status-fail {{ color: #c0392b; font-weight: bold; }}
            .status-error {{ color: #bdc3c7; font-weight: bold; font-style: italic; }}
            img {{ max-width: 250px; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.5); }}
            .summary {{ background: #fff; padding: 15px; border-radius: 5px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); display: inline-block; }}
        </style>
    </head>
    <body>
        <h1>Reporte de Estado de Lentes de Cámaras</h1>
        <div class="summary">
            <p><strong>Fecha de Inspección:</strong> {fecha_hoy}</p>
            <p><strong>Cámaras Analizadas en Total:</strong> {len(resultados)}</p>
        </div>
        
        <table>
            <tr>
                <th>Cámara y Sucursal</th>
                <th>Datos de Conexión</th>
                <th>Diagnóstico</th>
                <th>Evidencia Fotográfica</th>
            </tr>
    """
    
    resultados.sort(key=lambda x: 0 if "DESENFOCADA" in x["Estado"] else (1 if "ERROR" in x["Estado"] else 2))
    
    for r in resultados:
        clase_estado = "status-ok"
        if "DESENFOCADA" in r["Estado"]: clase_estado = "status-fail"
        elif "OFFLINE" in r["Estado"]: clase_estado = "status-error"
            
        evidencia_html = f"<img src='{r['Foto']}' alt='Evidencia'>" if r['Foto'] else "<span style='color:#ccc'>-</span>"

        html += f"""
            <tr>
                <td><strong>{r['Nombre']}</strong></td>
                <td>IP: {r['IP']}<br><small style='color:#7f8c8d'>Marca: {r['Marca']}</small></td>
                <td class='{clase_estado}'>{r['Estado']}</td>
                <td>{evidencia_html}</td>
            </tr>
        """
        
    html += """
        </table>
    </body>
    </html>
    """
    
    os.makedirs("reportes", exist_ok=True)
    nombre_archivo = f"reportes/INFORME_{datetime.now().strftime('%Y%m%d_%H%M')}.html"
    
    with open(nombre_archivo, "w", encoding="utf-8") as f:
        f.write(html)
        
    print(f"\n\n=======================================================")
    print(f"📊 ¡REPORTE WEB COMPILADO EXITOSAMENTE!")
    print(f"👉 Ve a la carpeta de tus Archivos y haz doble clic sobre: {os.path.abspath(nombre_archivo)}")
    print(f"=======================================================")

def menu_opcion_1():
    print("\n--- ANALIZAR UNA SOLA CÁMARA EN VIVO ---")
    ip_or_rtsp = input("Ingrese la IP o enlace RTSP de la cámara: ").strip()
    if not ip_or_rtsp:
        return

    if ip_or_rtsp.startswith("rtsp://") or ip_or_rtsp.startswith("http://"):
        rutas = [ip_or_rtsp]
    else:
        print(f"Generando combinaciones RTSP para la IP: {ip_or_rtsp}...")
        rutas = gestor_registro.generar_rutas_rtsp(ip_or_rtsp)

    print("\nIniciando visor en vivo (Presiona 'q' en la ventana para salir)...")
    blur_detector.check_camera_blur(rutas, threshold=UMBRAL_GLOBAL, automatico=False)

def analizar_servidores(lista_urls):
    todas_las_camaras = []
    
    print("\n--- OBTENIENDO CAMARAS ---")
    for url in lista_urls:
        print(f"Consultando servidor: {url}")
        xml_data = gestor_registro.descargar_lista_camaras(url, USUARIO_SRV, CLAVE_SRV)
        if xml_data:
            camaras = gestor_registro.interpretar_camaras(xml_data)
            todas_las_camaras.extend(camaras)
            print(f"  -> {len(camaras)} cámaras activas encontradas.")
    
    total = len(todas_las_camaras)
    if total == 0:
        print("\n❌ No se encontraron cámaras activas.")
        return

    print(f"\nSe encontraron {total} cámaras en total.")
    accion = input("¿Qué desea hacer?\n[1] Solo ver listado en pantalla\n[2] Ejecutar Análisis de Foco\nSeleccione (1 o 2): ").strip()

    if accion == "1":
        print("\n--- LISTADO DE CÁMARAS ---")
        for idx, c in enumerate(todas_las_camaras, 1):
            print(f"{idx}. {c['Nombre']} | IP: {c['IP']} | Marca: {c['Marca']}")
        print("--------------------------")
    elif accion == "2":
        print(f"\n⏳ Arrancando evaluación concurrente ({MAX_CAMARAS_SIMULTANEAS} a la vez)...")
        
        resultados_finales = []
        tiempo_inicio = time.time()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CAMARAS_SIMULTANEAS) as executor:
            futuros = {executor.submit(procesar_camara, c, UMBRAL_GLOBAL): c for c in todas_las_camaras}
            
            for futuro in concurrent.futures.as_completed(futuros):
                resultados_finales.append(futuro.result())
                    
        tiempo_fin = time.time()
        duracion_min = (tiempo_fin - tiempo_inicio) / 60.0
        
        print(f"\n✅ Análisis completado en {duracion_min:.1f} minutos.")
        generar_reporte_html(resultados_finales)
    else:
        print("❌ Opción inválida.")

def menu_opcion_2():
    print("\n--- LISTADO / ANÁLISIS DE SERVIDORES ---")
    print("1. Consultar TODOS los servidores")
    print("2. Consultar un servidor específico")
    print("0. Volver")
    
    opc = input("Seleccione una opción: ").strip()
    
    if opc == "1":
        analizar_servidores(SERVIDORES)
    elif opc == "2":
        for i, url in enumerate(SERVIDORES):
            print(f"  {i+1}. {url}")
        try:
            seleccion = int(input(f"Seleccione número de servidor (1-{len(SERVIDORES)}): ").strip())
            if 1 <= seleccion <= len(SERVIDORES):
                analizar_servidores([SERVIDORES[seleccion-1]])
            else:
                print("❌ Selección inválida.")
        except ValueError:
            print("❌ Entrada inválida.")
    elif opc == "0":
        return
    else:
        print("❌ Opción inválida.")

def menu_opcion_3():
    print("\n--- MONITOREO DE CÁMARA CORRIDA EN VIVO ---")
    ip_or_rtsp = input("Ingrese la IP o enlace RTSP de la cámara: ").strip()
    if not ip_or_rtsp:
        return

    if ip_or_rtsp.startswith("rtsp://") or ip_or_rtsp.startswith("http://"):
        rutas = [ip_or_rtsp]
    else:
        print(f"Generando combinaciones RTSP para la IP: {ip_or_rtsp}...")
        rutas = gestor_registro.generar_rutas_rtsp(ip_or_rtsp)

    print("\nIniciando conexión para protección de montaje en vivo...")
    scene_detector.check_camera_shift_live(rutas)

def main():
    while True:
        print("\n" + "="*50)
        print("   SISTEMA DE ANÁLISIS DE FOCO DE CÁMARAS")
        print("="*50)
        print("1. Analizar una sola cámara en vivo (Ingrese IP)")
        print("2. Ver listado y/o Analizar cámaras de servidores")
        print("3. Monitoreo en vivo de cámara corrida (Ingrese IP)")
        print("4. Salir")
        
        opcion = input("\nSeleccione una opción (1-4): ").strip()
        
        if opcion == "1":
            menu_opcion_1()
        elif opcion == "2":
            menu_opcion_2()
        elif opcion == "3":
            menu_opcion_3()
        elif opcion == "4" or opcion == "q" or opcion == "0":
            print("Saliendo del programa...")
            break
        else:
            print("❌ Opción no válida.")

if __name__ == "__main__":
    main()
