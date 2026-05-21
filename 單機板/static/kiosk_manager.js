function applyKioskMode(enabled) {
    if (enabled) {
        if (!document.fullscreenElement) {
            document.documentElement.requestFullscreen().catch(e => {
                console.log("全螢幕請求被阻擋，可能需要使用者點擊頁面。");
            });
        }
    } else {
        if (document.fullscreenElement) {
            document.exitFullscreen();
        }
    }
}

// 禁止 Esc 與 F11 逃脫 (僅在 Kiosk 模式開啟時)
window.addEventListener('keydown', (e) => {
    if (window.kioskEnabled) {
        if (e.key === 'F11' || e.key === 'Escape') {
            e.preventDefault();
        }
    }
});

// 如果設定為開啟，在頁面初次點擊時嘗試進入全螢幕
document.addEventListener('click', () => {
    if (window.kioskEnabled && !document.fullscreenElement) {
        applyKioskMode(true);
    }
}, { once: false });
