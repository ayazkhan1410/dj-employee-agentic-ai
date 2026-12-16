// Apply the saved palette before the browser draws the admin or its popups.
(() => {
    const key = 'brightcart.admin.theme';
    const root = document.documentElement;
    function apply(value) {
        const theme = value === 'dark' ? 'dark' : 'light';
        root.dataset.theme = theme;
        document.querySelectorAll('.appearance button').forEach(button => {
            button.setAttribute('aria-pressed', String(button.dataset.mode === theme));
        });
    }

    let saved;
    try {
        saved = localStorage.getItem(key);
    } catch {
        // The switch still works when browser storage is disabled.
    }
    apply(saved);

    document.addEventListener('DOMContentLoaded', () => {
        apply(root.dataset.theme);
        document.querySelector('.appearance')?.addEventListener('click', event => {
            const button = event.target.closest('button[data-mode]');
            if (!button) return;
            apply(button.dataset.mode);
            try {
                localStorage.setItem(key, root.dataset.theme);
            } catch {
                // Only this page will use the selected theme.
            }
        });
    });
    window.addEventListener('storage', event => {
        if (event.key === key) apply(event.newValue);
    });
})();
