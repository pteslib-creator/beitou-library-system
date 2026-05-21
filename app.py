from fastapi import FastAPI, Request, Form, File, UploadFile, Depends, HTTPException, Body
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os
import sys
import tempfile
import uuid
from datetime import datetime
import requests
import logging
from io import BytesIO

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)
from config_manager import ConfigManager
from webpac_api import WebPACApi
from google_cloud_api import GoogleCloudAPI
import secrets
import time
from starlette.concurrency import run_in_threadpool

# --- 全域管理與單例 ---
_webpac_instance = None

def get_webpac_api():
    global _webpac_instance
    if _webpac_instance is None:
        _webpac_instance = WebPACApi(school_no=config_manager.get_school_no())
    return _webpac_instance

# 紀錄最後一次收到網頁訊號的時間
last_heartbeat = time.time()
# 每次啟動產生隨機 Token，確保舊的 Cookie 無法繞過登入
SECRET_TOKEN = secrets.token_hex(16)

app = FastAPI()

# Mount static files
app.mount("/static", StaticFiles(directory=resource_path("static")), name="static")

templates = Jinja2Templates(directory=resource_path("templates"))

# Initialize managers
config_manager = ConfigManager()

# Basic authentication dependency
async def verify_admin(request: Request):
    token = request.cookies.get("admin_token")
    if token != SECRET_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True

def get_google_api():
    return GoogleCloudAPI(
        spreadsheet_id=config_manager.get_spreadsheet_id(),
        drive_folder_id=config_manager.get_drive_folder_id()
    )

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "request": request, 
            "manual_url": config_manager.get_manual_url(),
            "kiosk_mode": config_manager.get_kiosk_mode()
        }
    )

@app.post("/api/heartbeat")
async def heartbeat():
    global last_heartbeat
    last_heartbeat = time.time()
    return {"status": "ok"}

@app.get("/api/exhibitions")
async def get_exhibitions():
    try:
        api = get_google_api()
        ex_data = api.get_all_exhibitions()
        
        webpac = get_webpac_api()
        
        # 按書展名稱進行分組
        grouped = {}
        for item in ex_data:
            cat = item.get("書展名稱", "未分類")
            if cat not in grouped:
                grouped[cat] = []
            
            brn = item.get("系統編號(BRN)")
            grouped[cat].append({
                "brn": brn,
                "title": item.get("書名"),
                "author": item.get("作者"),
                "cover_url": f"/api/proxy/image?brn={brn}"
            })
            
        return JSONResponse(content={"status": "success", "data": grouped})
    except Exception as e:
        logger.error(f"Error in get_exhibitions: {e}")
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.get("/api/proxy/image")
async def proxy_image(brn: str):
    """圖片代理：由伺服器端抓取封面，解決 Session 權限問題"""
    if not brn:
        return StreamingResponse(open(resource_path("static/no_cover.png"), "rb"), media_type="image/png")
    
    try:
        webpac = get_webpac_api()
        # 移除自動補齊，並移除可能從試算表讀取的單引號標記
        safe_brn = str(brn).strip()
        if safe_brn.startswith("'"):
            safe_brn = safe_brn[1:]
            
        target_url = webpac.get_book_cover_url(safe_brn)
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://eschool.tp.edu.tw/library/query/index.action"
        }
        
        # 使用共用的 session
        resp = webpac.session.get(target_url, headers=headers, timeout=5)
        
        if resp.status_code == 200:
            content_len = len(resp.content)
            if content_len > 200:
                return StreamingResponse(BytesIO(resp.content), media_type=resp.headers.get("Content-Type", "image/jpeg"))
            else:
                logger.warning(f"Image for BRN {safe_brn} is too small: {content_len} bytes")
        else:
            logger.error(f"Failed to fetch image for BRN {safe_brn}: Status {resp.status_code}")
        
        # 失敗則回傳預設圖
        return StreamingResponse(open(resource_path("static/no_cover.png"), "rb"), media_type="image/png")
    except Exception as e:
        logger.error(f"Proxy image error for BRN {brn}: {e}")
        return StreamingResponse(open(resource_path("static/no_cover.png"), "rb"), media_type="image/png")

@app.get("/api/search")
async def search_api(keyword: str):
    try:
        api = get_webpac_api()
        # 使用執行緒池執行阻塞的網路請求，避免卡住心跳
        results = await run_in_threadpool(api.search_and_merge, keyword)
        return JSONResponse(content={"status": "success", "data": results})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.get("/api/announcements")
async def get_announcements():
    try:
        gapi = get_google_api()
        announcements = gapi.get_active_announcements()
        return JSONResponse(content={"status": "success", "data": announcements})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

# --- Admin Routes ---
@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    return templates.TemplateResponse(
        request=request, 
        name="admin.html", 
        context={
            "request": request,
            "kiosk_mode": config_manager.get_kiosk_mode()
        }
    )

@app.post("/api/login")
async def login(password: str = Form(...)):
    if config_manager.verify_password(password):
        response = JSONResponse(content={"status": "success"})
        # 使用動態產生的 SECRET_TOKEN
        response.set_cookie(key="admin_token", value=SECRET_TOKEN, httponly=True)
        return response
    return JSONResponse(content={"status": "error", "message": "密碼錯誤"})

@app.post("/api/logout")
async def logout():
    response = JSONResponse(content={"status": "success"})
    response.delete_cookie("admin_token")
    return response

@app.get("/api/admin/announcements", dependencies=[Depends(verify_admin)])
async def admin_get_announcements():
    try:
        gapi = get_google_api()
        announcements = gapi.get_all_announcements()
        return JSONResponse(content={"status": "success", "data": announcements})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.post("/api/admin/announcements", dependencies=[Depends(verify_admin)])
async def admin_add_announcement(
    title: str = Form(...),
    content: str = Form(...),
    start_time: str = Form(""),
    end_time: str = Form(""),
    attachment_url: str = Form(""),
    is_pinned: bool = Form(False)
):
    try:
        gapi = get_google_api()
        success = gapi.add_announcement(title, content, start_time, end_time, attachment_url, is_pinned)
        return JSONResponse(content={"status": "success" if success else "error"})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.post("/api/admin/announcements/reorder", dependencies=[Depends(verify_admin)])
async def admin_reorder_announcements(request: Request):
    try:
        data = await request.json()
        ids = data.get("ids", [])
        gapi = get_google_api()
        success = gapi.reorder_announcements(ids)
        return JSONResponse(content={"status": "success" if success else "error"})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.post("/api/admin/announcements/{row_id}", dependencies=[Depends(verify_admin)])
async def admin_update_announcement(
    row_id: str,
    title: str = Form(...),
    content: str = Form(...),
    start_time: str = Form(""),
    end_time: str = Form(""),
    attachment_url: str = Form(""),
    is_pinned: bool = Form(False)
):
    try:
        gapi = get_google_api()

        final_attachment = attachment_url if attachment_url else None
        
        success = gapi.update_announcement(row_id, title, content, start_time, end_time, final_attachment, is_pinned)
        return JSONResponse(content={"status": "success" if success else "error"})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.delete("/api/admin/announcements/{row_id}", dependencies=[Depends(verify_admin)])
async def admin_delete_announcement(row_id: str):
    try:
        gapi = get_google_api()
        success = gapi.delete_announcement(row_id)
        return JSONResponse(content={"status": "success" if success else "error"})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

# --- 書展管理 API ---

@app.get("/api/admin/exhibitions")
async def admin_get_exhibitions(auth: bool = Depends(verify_admin)):
    api = get_google_api()
    data = api.get_all_exhibitions()
    return {"status": "success", "data": data}

@app.post("/api/admin/exhibitions/add")
async def admin_add_exhibition(
    exhibition_name: str = Form(...),
    brn: str = Form(...),
    start_time: str = Form(None),
    end_time: str = Form(None),
    auth: bool = Depends(verify_admin)
):
    try:
        webpac = get_webpac_api()
        # 如果 brn 是登錄號，search_books 通常也能搜到，並回傳真正的 BRN
        books = await run_in_threadpool(webpac.search_books, brn)
        real_brn = brn
        title, author = "未知書名", "未知作者"
        if books:
            book = books[0]
            real_brn = book.get("brn") or brn 
            title, author = book.get("title") or "未知書名", book.get("auth") or "未知作者"
            
        api = get_google_api()
        row_id = str(uuid.uuid4())
        # ID, 書展名稱, BRN, 書名, 作者, 啟用, 開始時間, 結束時間
        # 使用單引號 ' 強制 Google Sheets 將 BRN 視為字串，保留前導零
        row_data = [row_id, exhibition_name, f"'{real_brn}", title, author, "TRUE", start_time or "", end_time or ""]
        api.exhibition_sheet.append_row(row_data)
        return {"status": "success", "data": {"title": title, "brn": real_brn}}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/admin/exhibitions/batch_delete")
async def admin_batch_delete_exhibition(ids: list = Body(...), auth: bool = Depends(verify_admin)):
    try:
        api = get_google_api()
        api.batch_delete_exhibitions(ids)
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.delete("/api/admin/exhibitions/{id}")
async def admin_delete_exhibition(id: str, auth: bool = Depends(verify_admin)):
    try:
        api = get_google_api()
        api.delete_exhibition_by_id(id)
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# --- Settings Routes ---
@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    return templates.TemplateResponse(
        request=request, 
        name="settings.html", 
        context={
            "request": request,
            "kiosk_mode": config_manager.get_kiosk_mode()
        }
    )

@app.get("/api/settings", dependencies=[Depends(verify_admin)])
async def get_settings():
    return JSONResponse(content={
        "status": "success",
        "data": {
            "spreadsheet_id": config_manager.get_spreadsheet_id(),
            "drive_folder_id": config_manager.get_drive_folder_id(),
            "manual_url": config_manager.get_manual_url(),
            "school_no": config_manager.get_school_no(),
            "kiosk_mode": config_manager.get_kiosk_mode(),
            "close_hotkey": config_manager.get_close_hotkey()
        }
    })

@app.post("/api/settings", dependencies=[Depends(verify_admin)])
async def update_settings(
    spreadsheet_id: str = Form(""),
    drive_folder_id: str = Form(""),
    manual_url: str = Form(""),
    school_no: str = Form(""),
    new_password: str = Form(""),
    kiosk_mode: bool = Form(False),
    close_hotkey: str = Form("ctrl+alt+shift+k")
):
    try:
        config_manager.update_config("spreadsheet_id", spreadsheet_id)
        config_manager.update_config("drive_folder_id", drive_folder_id)
        config_manager.update_config("manual_url", manual_url)
        config_manager.update_config("school_no", school_no)
        config_manager.update_config("kiosk_mode", kiosk_mode)
        config_manager.update_config("close_hotkey", close_hotkey)
        
        if new_password:
            config_manager.set_password(new_password)
            
        return JSONResponse(content={"status": "success"})
    except Exception as e:
        return JSONResponse(content={"status": "error", "message": str(e)})

@app.post("/api/settings/reset", dependencies=[Depends(verify_admin)])
async def reset_settings():
    try:
        config_manager.reset_to_defaults()
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
