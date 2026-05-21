import os
import sys
import subprocess
import shutil

def main():
    print("=" * 60)
    print("        北投國小圖書館系統 - 一鍵更新雲端版")
    print("=" * 60)
    print()

    # 1. 設置環境變數 PATH
    project_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    bin_dir = os.path.join(project_dir, "bin")
    git_cmd_dir = r"C:\Program Files\Git\cmd"

    paths = os.environ.get("PATH", "").split(os.pathsep)
    if bin_dir not in paths:
        paths.insert(0, bin_dir)
    if git_cmd_dir not in paths:
        paths.insert(0, git_cmd_dir)
    os.environ["PATH"] = os.pathsep.join(paths)

    # 2. 檢查 git 是否可用
    git_path = shutil.which("git")
    if not git_path:
        if os.path.exists(os.path.join(git_cmd_dir, "git.exe")):
            git_path = os.path.join(git_cmd_dir, "git.exe")
        else:
            print("❌ 錯誤：找不到 Git 主程式！")
            return

    # 檢查是否已初始化 Git
    git_dir = os.path.join(project_dir, ".git")
    if not os.path.exists(git_dir):
        print("❌ 錯誤：本地專案尚未進行 GitHub 綁定！")
        print("請先執行「1.第一次綁定GitHub帳號.bat」進行綁定。")
        return

    print("🔄 正在偵測檔案變更並上傳至 GitHub 雲端...")
    print()

    try:
        # 加到暫存區
        subprocess.run([git_path, "add", "."], cwd=project_dir, check=True)
        
        # 檢查是否有需要提交的變更
        res_status = subprocess.run([git_path, "status", "--porcelain"], cwd=project_dir, capture_output=True, text=True)
        if not res_status.stdout.strip():
            print("ℹ️ 本地檔案無任何變更，無需更新！")
            print("您的雲端版本目前已經是最新狀態。")
            return

        # 提交變更
        commit_msg = "Auto-update from local computer"
        subprocess.run([git_path, "commit", "-m", commit_msg], cwd=project_dir, check=True)
        print("✅ 成功提交變更。")

        # 推送到雲端
        print("📤 正在推送更新至 GitHub...")
        subprocess.run([git_path, "push", "origin", "main"], cwd=project_dir, check=True)
        
        print()
        print("=" * 60)
        print("🎉 更新已成功送出！")
        print("=" * 60)
        print("Render 雲端伺服器偵測到 GitHub 更新後，會在 2-3 分鐘內自動重新部署。")
        print("您的家長/老師查詢網頁將會自動換上最新版本，無需手動重開伺服器！")
        print("=" * 60)

    except subprocess.CalledProcessError as e:
        print(f"\n❌ 更新失敗！錯誤資訊: {e}")
        print("請確認您的網路連線是否正常，且已完成第一次綁定。")

if __name__ == "__main__":
    main()
