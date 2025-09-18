import cv2
import configparser
import os
import sys
from vision import capture_screen, find_template

def get_base_path():
    if getattr(sys, 'frozen', False): return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

BASE_PATH = get_base_path()

def run_debug():
    config = configparser.ConfigParser()
    config.read(os.path.join(BASE_PATH, 'config.ini'))

    try:
        monitor_number = int(config['BotSettings']['monitor_number'])
        thresholds = config['Thresholds']
        regions = {
            'minimap': (config.getint('MinimapRegion', 'x'), config.getint('MinimapRegion', 'y'), config.getint('MinimapRegion', 'width'), config.getint('MinimapRegion', 'height')),
            'battlelist': (config.getint('BattleListRegion', 'x'), config.getint('BattleListRegion', 'y'), config.getint('BattleListRegion', 'width'), config.getint('BattleListRegion', 'height')),
            'status': (config.getint('StatusRegion', 'x'), config.getint('StatusRegion', 'y'), config.getint('StatusRegion', 'width'), config.getint('StatusRegion', 'height')),
        }
    except Exception as e:
        print(f"Erro ao ler config.ini: {e}. Verifique se todas as zonas estão configuradas.")
        return

    while True:
        print("\n--- Ferramenta de Diagnóstico Visual ---")
        zone = input("Digite a ZONA a ser testada (minimap, battlelist, status) ou 'sair': ").lower()
        if zone == 'sair': break
        if zone not in regions:
            print(f"Zona '{zone}' inválida. Tente novamente.")
            continue
        
        image_name = input(f"Digite o NOME DA IMAGEM a ser procurada na zona '{zone}' (ex: wp1.png, battlevazia.png): ")
        template_path = os.path.join(BASE_PATH, f"images/{image_name}")

        if not os.path.exists(template_path):
            print(f"Erro: Arquivo não encontrado em '{template_path}'")
            continue
        
        search_region = regions[zone]
        threshold = float(thresholds['battle_threshold'] if 'battle' in image_name else thresholds['template_match'])

        print("\n--- Resumo ---")
        print(f"Procurando por: {image_name}")
        print(f"Na zona: {zone} {search_region}")
        print(f"Com confiança de: {threshold:.0%}")
        print("----------------")

        screen = capture_screen(monitor_number)
        if screen is None:
            print("Falha ao capturar a tela.")
            continue
            
        found_pos = find_template(screen, template_path, threshold=threshold, search_region=search_region)
        
        x, y, w, h = search_region
        cv2.rectangle(screen, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.putText(screen, zone, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

        if found_pos:
            print(f"✅ SUCESSO! Imagem encontrada em: {found_pos}")
            cv2.circle(screen, found_pos, 10, (0, 0, 255), 2)
            cv2.putText(screen, "ENCONTRADO!", (found_pos[0] + 15, found_pos[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        else:
            print(f"❌ FALHA! Imagem não encontrada.")
            cv2.putText(screen, "NAO ENCONTRADO", (x + 10, y + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        
        cv2.imshow("Resultado do Diagnóstico", screen)
        print("Janela de diagnóstico aberta. Pressione qualquer tecla na janela para fechar e testar novamente.")
        cv2.waitKey(0)
        cv2.destroyAllWindows()

if __name__ == "__main__":
    run_debug()