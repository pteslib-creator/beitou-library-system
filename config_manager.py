import json
import os
import hashlib
import sys

def get_base_path():
    if getattr(sys, 'frozen', False):
        # 如果是打包後的 exe，回傳 exe 所在的資料夾
        return os.path.dirname(sys.executable)
    # 如果是開發環境，回傳程式碼所在的資料夾
    return os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(get_base_path(), "config.json")

DEFAULT_CONFIG = {
    "spreadsheet_id": "",
    "drive_folder_id": "",
    "manual_url": "",
    "kiosk_mode": False,
    # Default password is "admin"
    "admin_password_hash": hashlib.sha256("admin".encode()).hexdigest(),
    "school_no": "423601",
    "close_hotkey": "ctrl+alt+shift+k"
}

class ConfigManager:
    def __init__(self):
        self.load_config()

    def load_config(self):
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded_config = json.load(f)
                    # 融合：以預設值為底，覆蓋上讀取到的設定
                    self.config = DEFAULT_CONFIG.copy()
                    self.config.update(loaded_config)
            else:
                self.config = DEFAULT_CONFIG.copy()
                self.save_config()
        except Exception as e:
            print(f"Error loading config: {e}")
            self.config = DEFAULT_CONFIG.copy()

    def save_config(self, config_data=None):
        if config_data is None:
            config_data = self.config
            
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config_data, f, ensure_ascii=False, indent=4)
        self.config = config_data

    def update_config(self, key, value):
        self.config[key] = value
        self.save_config()

    def verify_password(self, password):
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        return pwd_hash == self.config.get("admin_password_hash")

    def set_password(self, new_password):
        pwd_hash = hashlib.sha256(new_password.encode()).hexdigest()
        self.update_config("admin_password_hash", pwd_hash)

    def get_spreadsheet_id(self):
        return self.config.get("spreadsheet_id", "")

    def get_drive_folder_id(self):
        return self.config.get("drive_folder_id", "")
        
    def get_manual_url(self):
        return self.config.get("manual_url", "")
        
    def get_school_no(self):
        return self.config.get("school_no", "423601")

    def get_kiosk_mode(self):
        return self.config.get("kiosk_mode", False)

    def get_close_hotkey(self):
        return self.config.get("close_hotkey", "ctrl+alt+shift+k")

    def reset_to_defaults(self):
        self.config = DEFAULT_CONFIG.copy()
        self.save_config()
