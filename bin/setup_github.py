import os
import sys
import subprocess
import shutil

def main():
    print("=" * 60)
    print("        北投國小圖書館系統 - 首次 GitHub 綁定工具")
    print("=" * 60)
    print()

    # 1. 設置環境變數 PATH
    # 獲取當前腳本所在目錄的父目錄（專案根目錄）
    project_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    bin_dir = os.path.join(project_dir, "bin")
    git_cmd_dir = r"C:\Program Files\Git\cmd"

    # 將 bin 和 Git 的路徑加入 PATH
    paths = os.environ.get("PATH", "").split(os.pathsep)
    if bin_dir not in paths:
        paths.insert(0, bin_dir)
    if git_cmd_dir not in paths:
        paths.insert(0, git_cmd_dir)
    os.environ["PATH"] = os.pathsep.join(paths)

    # 2. 檢查 git 和 gh 是否可用
    git_path = shutil.which("git")
    gh_path = shutil.which("gh")

    if not git_path:
        # 如果 PATH 中找不到，嘗試直接指定常見路徑
        if os.path.exists(os.path.join(git_cmd_dir, "git.exe")):
            git_path = os.path.join(git_cmd_dir, "git.exe")
        else:
            print("❌ 錯誤：找不到 Git 主程式！")
            print("請確認您已安裝 Git (預設路徑：C:\\Program Files\\Git)。")
            print("如果您剛安裝完，請重開電腦後再試一次。")
            return

    if not gh_path:
        # 檢查本地 bin 目錄
        local_gh = os.path.join(bin_dir, "gh.exe")
        if os.path.exists(local_gh):
            gh_path = local_gh
        else:
            print("❌ 錯誤：找不到 GitHub CLI (gh.exe) 工具！")
            print(f"預期路徑：{local_gh}")
            return

    print("✅ 系統環境檢查完成！")
    print(f"   Git 路徑: {git_path}")
    print(f"   GitHub CLI 路徑: {gh_path}")
    print()
    print("正在準備連接您的 GitHub 帳號...")
    print("稍後瀏覽器會自動彈出，請在網頁中點擊綠色的「Authorize github」按鈕。")
    print("如果網頁要求輸入密碼或手機驗證碼，請依照畫面指示完成。")
    print("完成網頁驗證後，請回到這個視窗繼續。")
    print()
    input("👉 請按 [Enter] 鍵開始登入 GitHub...")
    print()

    # 3. 執行 gh auth login
    print("🔗 [1/4] 正在開啟瀏覽器進行 GitHub 登入驗證...")
    try:
        # 使用 gh 進行登入
        cmd_login = [gh_path, "auth", "login", "--hostname", "github.com", "-p", "https", "--web"]
        # 直接執行，讓標準輸入輸出與當前終端共用
        subprocess.run(cmd_login, check=True)
    except subprocess.CalledProcessError as e:
        print("\n❌ 登入失敗！請確認您已在網頁中完成授權。")
        return
    except Exception as e:
        print(f"\n❌ 執行登入時發生錯誤: {e}")
        return

    print("\n🎉 GitHub 登入驗證成功！")
    print()

    # 4. 初始化 Git 倉庫
    print("📂 [2/4] 正在初始化本地專案檔案...")
    
    # 檢查是否已有 .git 目錄
    git_dir = os.path.join(project_dir, ".git")
    is_new_git = not os.path.exists(git_dir)

    try:
        if is_new_git:
            subprocess.run([git_path, "init"], cwd=project_dir, check=True)
            # 設定預設分支為 main
            subprocess.run([git_path, "config", "init.defaultBranch", "main"], cwd=project_dir, check=True)
        
        # 設定使用者資訊（如果沒有設定的話）
        res_name = subprocess.run([git_path, "config", "user.name"], cwd=project_dir, capture_output=True, text=True)
        if not res_name.stdout.strip():
            # 設定預設值
            subprocess.run([git_path, "config", "user.name", "pteslib-creator"], cwd=project_dir, check=True)
            subprocess.run([git_path, "config", "user.email", "pteslib-creator@example.com"], cwd=project_dir, check=True)

        # 加到暫存區
        subprocess.run([git_path, "add", "."], cwd=project_dir, check=True)
        
        # 檢查是否有東西需要 commit
        res_status = subprocess.run([git_path, "status", "--porcelain"], cwd=project_dir, capture_output=True, text=True)
        if res_status.stdout.strip() or is_new_git:
            subprocess.run([git_path, "commit", "-m", "Initial commit for Beitou Library System"], cwd=project_dir, check=True)
            print("✅ 本地檔案提交成功！")
        else:
            print("ℹ️ 本地檔案無變更，無需提交。")
            
        # 確保當前分支名稱是 main
        subprocess.run([git_path, "branch", "-M", "main"], cwd=project_dir, check=True)

    except subprocess.CalledProcessError as e:
        print(f"\n❌ 初始化本地檔案失敗: {e}")
        return

    print()
    # 5. 創建遠端倉庫並推送
    print("☁️ [3/4] 正在雲端建立 GitHub 專案倉庫...")
    repo_name = "beitou-library-system"
    
    # 檢查該倉庫是否已在 GitHub 上存在
    repo_exists = False
    username = "pteslib-creator"
    try:
        # 取得使用者名稱
        res_user = subprocess.run([gh_path, "api", "user", "--jq", ".login"], capture_output=True, text=True, check=True)
        username = res_user.stdout.strip()
        full_repo = f"{username}/{repo_name}"
        
        # 檢查倉庫
        res_view = subprocess.run([gh_path, "repo", "view", full_repo], capture_output=True)
        if res_view.returncode == 0:
            repo_exists = True
            print(f"ℹ️ 偵測到雲端已存在名為「{repo_name}」的專案倉庫。")
    except Exception:
        pass

    try:
        if not repo_exists:
            # 建立並推送
            subprocess.run([gh_path, "repo", "create", repo_name, "--public", f"--source={project_dir}", "--remote=origin", "--push"], check=True)
            print("✅ 成功在 GitHub 建立新專案並完成上傳！")
        else:
            # 如果倉庫已存在，檢查本地 remote
            res_remote = subprocess.run([git_path, "remote"], cwd=project_dir, capture_output=True, text=True)
            if "origin" not in res_remote.stdout:
                # 取得倉庫網址
                res_url = subprocess.run([gh_path, "repo", "view", f"{username}/{repo_name}", "--json", "url", "--jq", ".url"], capture_output=True, text=True, check=True)
                repo_url = res_url.stdout.strip()
                subprocess.run([git_path, "remote", "add", "origin", repo_url], cwd=project_dir, check=True)
            
            print("正在將最新程式碼推送到現有雲端倉庫...")
            subprocess.run([git_path, "push", "-u", "origin", "main", "--force"], cwd=project_dir, check=True)
            print("✅ 成功將最新程式碼同步至 GitHub 倉庫！")

    except subprocess.CalledProcessError as e:
        print(f"\n❌ 建立或推送雲端倉庫失敗: {e}")
        print("提示：如果遇到錯誤，請確認您的 GitHub 帳號權限或網路連線。")
        return

    print()
    print("=" * 60)
    print("🎉 恭喜您！所有的程式碼都已經成功推送到 GitHub 了！")
    print("=" * 60)
    print()
    print("接下來的步驟：")
    print("1. 請登入您的 Render.com 帳號")
    print("2. 點擊「New」並選擇「Web Service」")
    print("3. 連接您的 GitHub 帳號，並選擇「beitou-library-system」專案")
    print("4. 在設定頁面中：")
    print("   - Build Command: pip install -r requirements.txt")
    print("   - Start Command: uvicorn app:app --host 0.0.0.0 --port $PORT")
    print("5. 記得在 Environment 中新增變數：")
    print("   - GOOGLE_CREDENTIALS_JSON = (請貼上您的 credentials.json 內容)")
    print()
    print("之後如果您的本機程式有任何修改，只要雙擊執行：")
    print("👉 「2.一鍵更新雲端版.bat」")
    print("系統就會自動把更新送到雲端，網頁版也會在幾分鐘後自動完成更新！")
    print("=" * 60)

if __name__ == "__main__":
    main()
