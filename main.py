import uvicorn
import webbrowser
import threading
import time
import socket
import subprocess
import os
import sys
import keyboard
from config_manager import ConfigManager

CURRENT_PORT = None

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(('127.0.0.1', port)) == 0

def open_browser(port):
    # 等待伺服器啟動
    for _ in range(20): # 最多等待 10 秒
        if is_port_in_use(port):
            break
        time.sleep(0.5)
    
    url = f"http://127.0.0.1:{port}"
    cm = ConfigManager()
    is_kiosk = cm.get_kiosk_mode()
    
    if is_kiosk:
        cmd = f'start msedge --kiosk {url} --edge-kiosk-type=fullscreen --no-first-run'
    else:
        cmd = f'start msedge --app={url} --no-first-run'
    
    try:
        subprocess.Popen(cmd, shell=True)
    except Exception as e:
        with open("error_log.txt", "a", encoding="utf-8") as f:
            f.write(f"\n[{time.ctime()}] 啟動瀏覽器失敗: {e}")

def setup_heartbeat_monitor():
    """ 監控網頁訊號，如果網頁關掉就自我解體 """
    try:
        import app
        import time
        while True:
            time.sleep(3)
            # 必須直接從 app 模組讀取，才能抓到被更新後的數值
            if time.time() - app.last_heartbeat > 30:
                # 嘗試殺掉可能殘留的 Edge
                try:
                    subprocess.run(["taskkill", "/F", "/IM", "msedge.exe", "/T"], shell=True, capture_output=True)
                except:
                    pass
                # 結束自己
                os._exit(0)
    except Exception as e:
        with open("error_log.txt", "a", encoding="utf-8") as f:
            f.write(f"\n[{time.ctime()}] 心跳監控異常: {e}")

def setup_hotkey():
    cm = ConfigManager()
    hotkey = cm.get_close_hotkey()
    
    def on_hotkey():
        # 強制結束所有相關進程
        try:
            subprocess.run(["taskkill", "/F", "/IM", "msedge.exe", "/T"], shell=True, capture_output=True)
            # 殺掉所有同名的程式進程，確保完全乾淨
            subprocess.run(["taskkill", "/F", "/IM", "北投國小館藏查詢系統.exe", "/T"], shell=True, capture_output=True)
        except:
            pass
        os._exit(0)
    
    try:
        keyboard.unhook_all()
        keyboard.add_hotkey(hotkey, on_hotkey)
    except Exception as e:
        with open("error_log.txt", "a", encoding="utf-8") as f:
            f.write(f"\n[{time.ctime()}] 設定熱鍵失敗: {e}")

def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

# 用於確保只有一個執行個體在運行的 Socket
singleton_socket = None

def check_singleton():
    global singleton_socket
    try:
        singleton_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        singleton_socket.bind(('127.0.0.1', 42360)) 
    except socket.error:
        return False
    return True

if __name__ == "__main__":
    # 0. 先強行殺掉之前的殘留
    try:
        my_pid = os.getpid()
        # 使用 taskkill 強制結束所有其他同名進程
        subprocess.run(f'taskkill /F /IM "北投國小館藏查詢系統.exe" /FI "PID ne {my_pid}"', shell=True, capture_output=True)
    except:
        pass

    # 1. 檢查是否重複執行
    if not check_singleton():
        sys.exit(0)

    port = get_free_port()
    CURRENT_PORT = port
    
    # 2. 啟動瀏覽器
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()
    
    # 3. 啟動熱鍵與心跳監聽
    threading.Thread(target=setup_hotkey, daemon=True).start()
    threading.Thread(target=setup_heartbeat_monitor, daemon=True).start()
    
    # 4. 啟動 FastAPI 伺服器
    try:
        from app import app
        uvicorn.run(app, host="127.0.0.1", port=port, reload=False, access_log=False, log_config=None)
    except:
        os._exit(0)
