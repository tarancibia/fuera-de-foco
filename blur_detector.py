import cv2
import sys
import argparse
import time
import os
from datetime import datetime

def variance_of_laplacian(image):
    return cv2.Laplacian(image, cv2.CV_64F).var()

def check_blur(image_path, threshold=100.0):
    print(f"\nAnalizando la imagen: {image_path}...")
    image = cv2.imread(image_path)
    if image is None:
        print(f"  ❌ Error: No se pudo leer la imagen '{image_path}'. Verifica que el archivo exista.")
        return

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    focus_measure = variance_of_laplacian(gray)
    
    print(f"  📊 Nivel de enfoque calculado: {focus_measure:.2f}")

    if focus_measure < threshold:
        print(f"  🚨 ¡ALARMA ACTIVADA! ")
        print(f"      Motivo: La imagen está FUERA DE FOCO o BORROSA.")
        print(f"      (El nivel de enfoque está por debajo del umbral de {threshold})")
        print("\a") 
    else:
        print(f"  ✅ OK: La imagen está nítida y bien enfocada.")

def check_camera_blur(camera_id=0, threshold=100.0, automatico=False, duracion=5):
    print(f"\nIniciando conexión de cámara...")
    
    cap = None
    # Si recibimos un listado de RTSPs (Brute-Force de claves), probar hasta conectar
    if isinstance(camera_id, list):
        for url in camera_id:
            # Opción rápida de timeout en OpenCV para no colgarse 30s si está off y forzar TCP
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
        return False, None

    if not automatico:
        print("\nPresiona la tecla 'q' en la ventana visual para cerrar el programa libremente.")
        cv2.namedWindow("Detector de Desenfoque", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("Detector de Desenfoque", 800, 600) 
    else:
        print(f"Iniciando MODO AUTOMÁTICO de análisis por {duracion} segundos. Por favor espera.")

    tiempo_inicio = time.time()
    desenfoque_activo = False
    ultimo_frame = None
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("\n  ❌ Error al leer el flujo de video en vivo.")
            break
            
        # Redimensionar antes del análisis
        frame = cv2.resize(frame, (800, 600))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        focus_measure = variance_of_laplacian(gray)
        
        texto = "OK (Cámara Enfocada)"
        color = (0, 255, 0)
        
        if focus_measure < threshold:
            texto = "¡ALARMA! (Borrosa)"
            color = (0, 0, 255)
            desenfoque_activo = True
        else:
            desenfoque_activo = False
            
        ultimo_frame = frame.copy()
        
        if not automatico:
            # Imprime visual
            if desenfoque_activo:
                print(f"\r  🚨 Desenfoque detectado (Enfoque actual: {focus_measure:.2f})\a", end="")
            
            info = f"{texto} - Nivel Enfoque: {focus_measure:.2f}"
            cv2.putText(frame, info, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            cv2.imshow("Detector de Desenfoque", frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        else:
            # Imprime progreso silencioso
            print(f"\r  🔍 Evaluando en segundo plano... Puntuación actual: {focus_measure:.2f}  ", end="")
            
            # Cortar si pasaron los X segundos asignados
            if (time.time() - tiempo_inicio) >= duracion:
                break
            
    cap.release()
    
    # Evaluar foto final al terminar
    if automatico:
        if desenfoque_activo and ultimo_frame is not None:
            os.makedirs("alertas", exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ruta_imagen = f"alertas/alerta_CAM_{timestamp}.jpg"
            cv2.imwrite(ruta_imagen, ultimo_frame)
            print(f"\n\n📸 ¡Atención! Se reportó la cámara borrosa tras {duracion} segundos.")
            print(f"👉 Evidencia fotográfica guardada en: {ruta_imagen}")
            return True, ruta_imagen
        else:
            print(f"\n\n✅ Revisión de los {duracion} segundos superada. Cámara enfocada. No se guardan reportes.")
            return False, None
    else:
        cv2.destroyAllWindows()
        print("\nAnálisis general finalizado.")
        return False, None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Detector automático de desenfoque de cámaras e imágenes")
    parser.add_argument("-i", "--image", type=str, help="Ruta de la imagen a analizar")
    parser.add_argument("-c", "--camera", action="store_true", help="Analizar usando webcam local")
    parser.add_argument("-s", "--stream", type=str, help="Enlace de cámara red IP (RTSP/HTTP)")
    parser.add_argument("-t", "--threshold", type=float, default=100.0, help="Límite matemático de enfoque requerido")
    
    # Nuevas banderas de automatización
    parser.add_argument("-a", "--auto", action="store_true", help="Activa el modo de auto captura y guardado en background")
    parser.add_argument("-d", "--duracion", type=int, default=5, help="Los segundos a esperar leyendo video en el modo --auto")
    
    args = parser.parse_args()

    if args.camera:
        check_camera_blur(0, args.threshold, args.auto, args.duracion)
    elif args.stream:
        check_camera_blur(args.stream, args.threshold, args.auto, args.duracion)
    elif args.image:
        check_blur(args.image, args.threshold)
    else:
        print("⚠️ ¡Falta especificar un comando base de origen! Usa --camera, --stream o --image")

