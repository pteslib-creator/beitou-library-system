// 每 5 秒發送一次心跳訊號給後端，確保後端知道瀏覽器還在運行
function startHeartbeat() {
    setInterval(function() {
        fetch('/api/heartbeat', {
            method: 'POST',
            cache: 'no-cache'
        }).catch(err => console.log('Heartbeat failed.'));
    }, 3000);
}

document.addEventListener('DOMContentLoaded', startHeartbeat);
