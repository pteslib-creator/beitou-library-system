import os
import gspread
import uuid
from datetime import datetime
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import logging

logger = logging.getLogger(__name__)

# Scopes for Google Sheets and Drive
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

import sys

def get_base_path():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

CREDENTIALS_FILE = os.path.join(get_base_path(), 'credentials.json')

class GoogleCloudAPI:
    def __init__(self, spreadsheet_id, drive_folder_id=""):
        self.spreadsheet_id = spreadsheet_id
        self.drive_folder_id = drive_folder_id
        self.credentials = None
        self.client = None
        self.drive_service = None
        self.sheet = None
        self.exhibition_sheet = None
        
        self._authenticate()

    def _authenticate(self):
        try:
            import json
            # 1. 優先嘗試從環境變數讀取 (雲端版使用)
            env_creds = os.environ.get('GOOGLE_CREDENTIALS_JSON')
            if env_creds:
                creds_info = json.loads(env_creds)
                self.credentials = Credentials.from_service_account_info(
                    creds_info, scopes=SCOPES)
            # 2. 如果沒有環境變數，則讀取實體檔案 (單機版使用)
            elif os.path.exists(CREDENTIALS_FILE):
                self.credentials = Credentials.from_service_account_file(
                    CREDENTIALS_FILE, scopes=SCOPES)
            else:
                logger.error(f"Credentials file {CREDENTIALS_FILE} not found and GOOGLE_CREDENTIALS_JSON env var not set.")
                return

            self.client = gspread.authorize(self.credentials)
            self.drive_service = build('drive', 'v3', credentials=self.credentials)
            
            if self.spreadsheet_id:
                self._init_sheet()
        except Exception as e:
            logger.error(f"Failed to authenticate with Google Cloud: {e}")

    def _init_sheet(self):
        try:
            self.spreadsheet = self.client.open_by_key(self.spreadsheet_id)
            # Try to get the first worksheet, or create one named "Announcements"
            try:
                self.sheet = self.spreadsheet.worksheet("公告")
            except gspread.exceptions.WorksheetNotFound:
                self.sheet = self.spreadsheet.sheet1
                self.sheet.update_title("公告")
            
            # Ensure headers exist
            headers = self.sheet.row_values(1)
            expected_headers = ["ID", "標題", "內容", "發布時間", "下架時間", "附件網址", "建立時間", "置頂"]
            if not headers or headers[0] != "ID":
                self.sheet.insert_row(expected_headers, 1)
            elif len(headers) < 8 or headers[7] != "置頂":
                self.sheet.update_cell(1, 8, "置頂")

            # Initialize Exhibition Sheet
            titles = [s.title for s in self.spreadsheet.worksheets()]
            if '書展' not in titles:
                # ID, 書展名稱, 系統編號(BRN), 書名, 作者, 啟用, 開始時間, 結束時間
                self.exhibition_sheet = self.spreadsheet.add_worksheet(title="書展", rows=100, cols=8)
                self.exhibition_sheet.append_row(["ID", "書展名稱", "系統編號(BRN)", "書名", "作者", "啟用", "開始時間", "結束時間"])
            else:
                self.exhibition_sheet = self.spreadsheet.worksheet("書展")
                # 檢查並補齊新欄位
                headers = self.exhibition_sheet.row_values(1)
                if "開始時間" not in headers:
                    self.exhibition_sheet.update_cell(1, 7, "開始時間")
                if "結束時間" not in headers:
                    self.exhibition_sheet.update_cell(1, 8, "結束時間")
        except Exception as e:
            logger.error(f"Failed to initialize spreadsheet: {e}")

    def get_all_exhibitions(self):
        if not self.exhibition_sheet:
            return []
        try:
            data = self.exhibition_sheet.get_all_records()
            # 確保 BRN 是字串，保留原始位數與前導零，並移除可能存在的 Excel 格式化引號
            for item in data:
                if "系統編號(BRN)" in item:
                    brn_val = str(item["系統編號(BRN)"]).strip()
                    if brn_val.startswith("'"):
                        brn_val = brn_val[1:]
                    item["系統編號(BRN)"] = brn_val
            return data
        except Exception as e:
            logger.error(f"Error fetching exhibitions: {e}")
            return []

    def batch_delete_exhibitions(self, ids):
        """批次刪除書展項目"""
        if not ids or not self.exhibition_sheet: return True
        try:
            all_data = self.exhibition_sheet.get_all_values()
            header = all_data[0]
            new_rows = [header]
            for row in all_data[1:]:
                if row[0] not in ids:
                    new_rows.append(row)
            
            self.exhibition_sheet.clear()
            self.exhibition_sheet.update('A1', new_rows)
            return True
        except Exception as e:
            logger.error(f"Error batch deleting: {e}")
            return False

    def delete_exhibition_by_id(self, row_id):
        """刪除單筆書展項目 (使用定位刪除，較快)"""
        if not self.exhibition_sheet: return False
        try:
            cell = self.exhibition_sheet.find(row_id, in_column=1)
            if cell:
                self.exhibition_sheet.delete_rows(cell.row)
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting single exhibition: {e}")
            return False

    def get_all_announcements(self):
        if not self.sheet:
            return []
        try:
            records = self.sheet.get_all_records()
            return records
        except Exception as e:
            logger.error(f"Error fetching announcements: {e}")
            return []

    def get_active_announcements(self):
        records = self.get_all_announcements()
        active = []
        now = datetime.now()
        
        for r in records:
            start_str = str(r.get("發布時間", "")).strip()
            end_str = str(r.get("下架時間", "")).strip()
            
            # Simple check: if no date is set, it's active
            is_active = True
            
            try:
                if start_str:
                    start_date = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
                    if now < start_date:
                        is_active = False
            except ValueError:
                pass # Ignore malformed dates
                
            try:
                if end_str:
                    end_date = datetime.strptime(end_str, "%Y-%m-%d %H:%M")
                    if now > end_date:
                        is_active = False
            except ValueError:
                pass

            if is_active:
                active.append(r)
                
        # Sort by pinned (True first), preserve sheet row order otherwise (since Python sort is stable)
        return sorted(active, key=lambda x: str(x.get("置頂", "")) == "TRUE", reverse=True)

    def add_announcement(self, title, content, start_time="", end_time="", attachment_url="", is_pinned=False):
        if not self.sheet:
            return False
            
        row_id = str(uuid.uuid4())
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        row_data = [
            row_id,
            title,
            content,
            start_time,
            end_time,
            attachment_url,
            created_at,
            "TRUE" if is_pinned else "FALSE"
        ]
        try:
            self.sheet.append_row(row_data)
            return True
        except Exception as e:
            logger.error(f"Error adding announcement: {e}")
            return False

    def update_announcement(self, row_id, title, content, start_time="", end_time="", attachment_url=None, is_pinned=False):
        if not self.sheet:
            return False
            
        try:
            cell = self.sheet.find(row_id, in_column=1)
            if cell:
                row_idx = cell.row
                # Get current row to preserve created_at and attachment if not updated
                current_row = self.sheet.row_values(row_idx)
                # Pad to 8 columns if needed
                current_row.extend([''] * (8 - len(current_row)))
                
                new_attachment = attachment_url if attachment_url is not None else current_row[5]
                
                updated_row = [
                    row_id,
                    title,
                    content,
                    start_time,
                    end_time,
                    new_attachment,
                    current_row[6], # Keep original creation time
                    "TRUE" if is_pinned else "FALSE"
                ]
                # Update cells in row
                cell_range = f'A{row_idx}:H{row_idx}'
                self.sheet.update(range_name=cell_range, values=[updated_row])
                return True
        except gspread.exceptions.CellNotFound:
            pass
        except Exception as e:
            logger.error(f"Error updating announcement: {e}")
            return False

    def delete_announcement(self, row_id):
        if not self.sheet:
            return False
            
        try:
            cell = self.sheet.find(row_id, in_column=1)
            if cell:
                self.sheet.delete_rows(cell.row)
                return True
        except gspread.exceptions.CellNotFound:
            pass
        except Exception as e:
            logger.error(f"Error deleting announcement: {e}")
            return False

    def reorder_announcements(self, ordered_ids):
        if not self.sheet or not ordered_ids:
            return False
            
        try:
            all_data = self.sheet.get_all_values()
            if not all_data: return False
            
            header = all_data[0]
            rows = all_data[1:]
            
            # Map row by ID
            row_dict = {row[0]: row for row in rows if len(row) > 0}
            
            new_rows = [header]
            # Add rows in the requested order
            for row_id in ordered_ids:
                if row_id in row_dict:
                    new_rows.append(row_dict.pop(row_id))
                    
            # Append any remaining rows (just in case they were left out of ordered_ids)
            for row in row_dict.values():
                new_rows.append(row)
                
            self.sheet.clear()
            self.sheet.update('A1', new_rows)
            return True
        except Exception as e:
            logger.error(f"Error reordering announcements: {e}")
            return False


    def upload_file_to_drive(self, file_path, file_name, mime_type=None):
        if not self.drive_service or not self.drive_folder_id:
            logger.error("Drive service not initialized or folder ID missing.")
            return None
            
        try:
            file_metadata = {
                'name': file_name,
                'parents': [self.drive_folder_id]
            }
            media = MediaFileUpload(file_path, mimetype=mime_type, resumable=True)
            file = self.drive_service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id, webViewLink',
                supportsAllDrives=True
            ).execute()
            
            # Make it publicly readable, but catch errors if domain restricts it
            try:
                self.drive_service.permissions().create(
                    fileId=file.get('id'),
                    body={'type': 'anyone', 'role': 'reader'},
                    supportsAllDrives=True
                ).execute()
            except Exception as perm_err:
                logger.warning(f"Could not set public permission (might be restricted by domain): {perm_err}")
                
            return file.get('webViewLink')
        except Exception as e:
            logger.error(f"Error uploading file to Drive: {e}")
            return None
