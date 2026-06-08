// Real-time notifications via WebSocket + Redis
(function () {
    if (!window.SCHOOL_AI_USER_ID) return;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(`${protocol}//${window.location.host}/ws/notifications/`);

    socket.onmessage = function (event) {
        try {
            const data = JSON.parse(event.data);
            showToast(data.message || 'اعلان جدید', data.level || 'info');
        } catch (e) {
            console.warn('notify parse error', e);
        }
    };

    socket.onclose = function () { /* intentional close on logout/navigation */ };

    function showToast(message, level) {
        const el = document.createElement('div');
        el.className = 'alert alert-' + (level === 'error' ? 'error' : level === 'success' ? 'success' : 'info');
        el.style.cssText = 'position:fixed;top:1rem;left:1rem;z-index:9999;max-width:24rem;';
        el.innerHTML = '<span>' + message + '</span>';
        document.body.appendChild(el);
        setTimeout(function () { el.remove(); }, 5000);
    }

    document.querySelectorAll('form[action$="/logout/"]').forEach(function (form) {
        form.addEventListener('submit', function () {
            if (socket.readyState === WebSocket.OPEN) {
                socket.close(1000, 'logout');
            }
        });
    });
})();
