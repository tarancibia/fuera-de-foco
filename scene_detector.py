import cv2
import sys
import os
import math
import statistics
import numpy as np

def check_scene_shift(ref_image_path, actual_image_path, threshold_similitud=0.20, threshold_traslacion=30.0, threshold_zoom=0.02):
    """
    Compara dos imágenes usando el algoritmo ORB y Transformaciones Afines para detectar 
    manipulaciones físicas, cambios totales de escena, giros o alteraciones en el zoom.
    
    Parámetros de Calibración:
    --------------------------
    - threshold_similitud (float): Tolerancia a la pérdida de objetos visuales (0.0 a 1.0). 
        Un valor de 0.20 significa que NO disparará alarma estructural mientras el 20% de la
        habitación siga reconociéndose. Ayuda a evitar falsos positivos por sombras o personas.
        
    - threshold_traslacion (float): Tolerancia al giro/corrimiento (medido en píxeles).
        Calcula la distancia física (X, Y) recorrida por los objetos de la foto. Si sobrepasa 
        esta cantidad (ej: 30.0 px sobre la imagen estandarizada de 800x600), la cámara fue movida.
        
    - threshold_zoom (float): Tolerancia a la alteración de la lente/foco (escala).
        Un valor de 0.03 equivale a permitir solo un 3% de variación. Si la "lupa" de la foto
        se acerca o se aleja superando este porcentaje, se dispara la alarma.
    """
    print(f"\n[ORB] Analizando:\n Ref: {ref_image_path}\n Act: {actual_image_path}")
    
    if not os.path.exists(ref_image_path) or not os.path.exists(actual_image_path):
        print("  ❌ Error: Una o ambas imágenes no existen. Verifica las rutas.")
        return False

    img_ref = cv2.imread(ref_image_path, cv2.IMREAD_GRAYSCALE)
    img_act = cv2.imread(actual_image_path, cv2.IMREAD_GRAYSCALE)

    if img_ref is None or img_act is None:
        print("  ❌ Error: No se pudieron leer las imágenes.")
        return False

    # Redimensionamos a tamaño fijo para estandarizar (igual que el analizador de foco)
    dim = (800, 600)
    img_ref = cv2.resize(img_ref, dim)
    img_act = cv2.resize(img_act, dim)

    # 1. Inicializar el detector ORB (máximo 1000 puntos clave para mayor velocidad)
    orb = cv2.ORB_create(nfeatures=1000)

    # 2. Encontrar Keypoints y Descriptores
    kp1, des1 = orb.detectAndCompute(img_ref, None)
    kp2, des2 = orb.detectAndCompute(img_act, None)
    
    if des1 is None or des2 is None:
        print("  ❌ No se pudieron encontrar características en las imágenes.")
        return False

    # 3. Emparejar características usando Fuerza Bruta (Brute-Force Matcher)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(des1, des2)
    
    # 4. Ordenar los matches por distancia (los mejores primero)
    matches = sorted(matches, key=lambda x: x.distance)

    # Calcular la métrica de similitud
    num_matches = len(matches)
    # Porcentaje aproximado respecto de los puntos iniciales
    puntos_referencia = len(kp1)
    
    # Si la imagen era blanca/sin puntos:
    if puntos_referencia == 0:
        return False

    porcentaje_similitud = num_matches / puntos_referencia
    
    print(f"  📊 Puntos Clave Extraídos: {puntos_referencia}")
    print(f"  📊 Emparejamientos Logrados (Matches): {num_matches}")
    print(f"  📊 Índice de Similitud: {porcentaje_similitud*100:.1f}%")

    ha_cambiado = porcentaje_similitud < threshold_similitud

    escala_zoom = 1.0
    desplazamiento_promedio = 0.0
    
    if num_matches > 10:
        # Extraer coordenadas de los buenos emparejamientos
        src_pts = np.float32([kp1[m.queryIdx].pt for m in matches[:200]]).reshape(-1, 1, 2)
        dst_pts = np.float32([kp2[m.trainIdx].pt for m in matches[:200]]).reshape(-1, 1, 2)
        
        # Calcular Matriz de Transformación Afín
        M, inliers = cv2.estimateAffinePartial2D(src_pts, dst_pts)
        
        if M is not None:
            # Calcular Escala (Zoom) combinando los componentes de rotación y escala de la matriz
            escala_zoom = math.sqrt(M[0,0]**2 + M[1,0]**2)
            
            # Calcular Traslación total
            tx = M[0, 2]
            ty = M[1, 2]
            desplazamiento_promedio = math.hypot(tx, ty)
            
            print(f"  📏 Traslación Geométrica: {desplazamiento_promedio:.1f} píxeles")
            print(f"  🔍 Variación de Escala (Zoom): {escala_zoom:.3f}x")
            
            # Disparar alarma si el desplazamiento o zoom supera nuestros límites personalizables (arriba)
            if desplazamiento_promedio > threshold_traslacion:
                ha_cambiado = True
                print(f"  ⚠️ TRASLACIÓN DETECTADA (Mayor a {threshold_traslacion}px)")
            
            if escala_zoom < (1.0 - threshold_zoom) or escala_zoom > (1.0 + threshold_zoom):
                ha_cambiado = True
                print(f"  ⚠️ ZOOM/CAMBIO FOCAL DETECTADO (Variación mayor al {threshold_zoom*100:.1f}%)")

    if ha_cambiado:
        print(f"  🚨 ¡ALARMA! CÁMARA CORRIDA O CAMBIO DE ESCENA DETECTADO.")
    else:
        print(f"  ✅ OK: La escena coincide perfectamente con la de referencia.")

    # 5. Dibujar los emparejamientos visualmente (tomamos el top 50 para que no sea un desorden visual)
    top_matches = matches[:50]
    matched_img = cv2.drawMatches(img_ref, kp1, img_act, kp2, top_matches, None, flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
    
    # Agregar leyenda a la imagen
    color = (0, 0, 255) if ha_cambiado else (0, 255, 0)
    texto_estado = "ALARMA: CAMARA CORRIDA" if ha_cambiado else "OK: ESCENA CORRECTA"
    
    cv2.putText(matched_img, f"Estado: {texto_estado}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3)
    cv2.putText(matched_img, f"Similitud ORB: {porcentaje_similitud*100:.1f}%", (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    
    # Mostrar la imagen
    print("\nAbriendo ventana visual. Presiona la tecla 'q' en la ventana de la imagen para cerrarla.")
    cv2.namedWindow('Comparacion ORB (Presiona Q para cerrar)', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('Comparacion ORB (Presiona Q para cerrar)', 1280, 480)
    cv2.imshow('Comparacion ORB (Presiona Q para cerrar)', matched_img)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

    return ha_cambiado

def check_camera_shift_live(camera_id, threshold_similitud=0.20, threshold_traslacion=30.0, threshold_zoom=0.03):
    print(f"\nIniciando conexión de cámara...")
    
    cap = None
    if isinstance(camera_id, list):
        for url in camera_id:
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|timeout;5000000"
            cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
            if cap.isOpened():
                ret, _ = cap.read()
                if ret:
                    print(f"  ✅ Conectado exitosamente con credencial detectada.")
                    break
            if cap is not None:
                cap.release()
    else:
        cap = cv2.VideoCapture(camera_id)
        
    if cap is None or not cap.isOpened():
        print("  ❌ Error: No se pudo abrir la cámara. Revisa credenciales o red.")
        return False

    print("\n[LIVE] Extrayendo el PRIMER FRAME válido como REFERENCIA. Por favor espera...")
    ref_frame = None
    for i in range(10): # Intentar hasta 10 veces por si hay frames vacíos al inicio
        ret, frame = cap.read()
        if ret and frame is not None:
            ref_frame = frame
            break

    if ref_frame is None:
        print("  ❌ Error: La cámara devuelve un stream vacío.")
        cap.release()
        return False

    dim = (800, 600)
    img_ref = cv2.resize(ref_frame, dim)
    img_ref_gray = cv2.cvtColor(img_ref, cv2.COLOR_BGR2GRAY)
    
    orb = cv2.ORB_create(nfeatures=1000)
    kp1, des1 = orb.detectAndCompute(img_ref_gray, None)
    
    if des1 is None:
        print("  ❌ Error: No se detectan características en el lugar. Apunta a una zona con más objetos.")
        cap.release()
        return False
        
    puntos_referencia = len(kp1)
    
    print("\nPresiona la tecla 'q' en la ventana de video para finalizar el monitoreo libremente.")
    cv2.namedWindow('Monitoreo en Vivo (RTSP) - Presiona Q para salir', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('Monitoreo en Vivo (RTSP) - Presiona Q para salir', 1280, 480)

    # Evitamos imprimir las métricas matemáticas frenéticamente limitando la consola:
    frame_count = 0
    
    while True:
        ret, frame_act = cap.read()
        if not ret:
            print("\n  ❌ Error al leer el flujo RTSP. Pérdida de conexión.")
            break
            
        img_act = cv2.resize(frame_act, dim)
        img_act_gray = cv2.cvtColor(img_act, cv2.COLOR_BGR2GRAY)
        
        kp2, des2 = orb.detectAndCompute(img_act_gray, None)
        
        ha_cambiado = True # Asumimos que cambió si no logra hacer match
        porcentaje_similitud = 0
        desplazamiento_promedio = 0.0
        escala_zoom = 1.0
        
        matches = []
        if des2 is not None:
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = bf.match(des1, des2)
            matches = sorted(matches, key=lambda x: x.distance)
            
            num_matches = len(matches)
            porcentaje_similitud = num_matches / puntos_referencia
            
            ha_cambiado = porcentaje_similitud < threshold_similitud
            
            if num_matches > 10:
                src_pts = np.float32([kp1[m.queryIdx].pt for m in matches[:200]]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp2[m.trainIdx].pt for m in matches[:200]]).reshape(-1, 1, 2)
                M, _ = cv2.estimateAffinePartial2D(src_pts, dst_pts)
                
                if M is not None:
                    escala_zoom = math.sqrt(M[0,0]**2 + M[1,0]**2)
                    tx, ty = M[0, 2], M[1, 2]
                    desplazamiento_promedio = math.hypot(tx, ty)
                    
                    if desplazamiento_promedio > threshold_traslacion: ha_cambiado = True
                    if escala_zoom < (1.0 - threshold_zoom) or escala_zoom > (1.0 + threshold_zoom): ha_cambiado = True

        # Renderizar Visual (cada iteración)
        top_matches = matches[:50]
        matched_img = cv2.drawMatches(img_ref_gray, kp1, img_act_gray, kp2, top_matches, None, flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
        
        # Superponer texto de resultado
        color = (0, 0, 255) if ha_cambiado else (0, 255, 0)
        texto_estado = "ALARMA: CAMARA CORRIDA" if ha_cambiado else "OK: ESCENA CORRECTA"
        
        cv2.putText(matched_img, f"Estado: {texto_estado}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3)
        cv2.putText(matched_img, f"Similitud ORB: {porcentaje_similitud*100:.1f}%", (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        cv2.putText(matched_img, f"Traslacion: {desplazamiento_promedio:.1f}x Zoom: {escala_zoom:.3f}x", (20, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)

        if ha_cambiado:
            # Imprimir consola solo a veces para no hacer spam si hubo un cambio
            if frame_count % 10 == 0:
                print(f"\r[ALERTA] Desviacion visual detectada (Tras: {desplazamiento_promedio:.1f}px | Zoom: {escala_zoom:.3f}x)          ", end="", flush=True)

        cv2.imshow('Monitoreo en Vivo (RTSP) - Presiona Q para salir', matched_img)
        
        frame_count += 1
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("\nMonitoreo cancelado por el usuario.")
            break

    cap.release()
    cv2.destroyAllWindows()
    return False

if __name__ == "__main__":
    if len(sys.argv) == 3:
        check_scene_shift(sys.argv[1], sys.argv[2])
    else:
        print("Uso: python scene_detector.py <foto_referencia> <foto_actual>")
