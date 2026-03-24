document.addEventListener('DOMContentLoaded', () => {
    // 1. Navigation Highlighting
    const navLinks = document.querySelectorAll('.nav-links a');
    const currentPath = window.location.pathname;
    navLinks.forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
            link.style.color = 'var(--primary)';
        }
    });

    // 2. Global Platform Stats (Index Page)
    if (document.getElementById('platform-stats')) {
        fetch('/api/admin/stats')
            .then(res => res.json())
            .then(data => {
                const tc = document.getElementById('total-comp');
                const ar = document.getElementById('avg-ratio');
                const ds = document.getElementById('data-saved');
                if (tc) tc.textContent = data.total_compressions;
                if (ar) ar.textContent = data.average_ratio;
                if (ds) ds.textContent = data.total_data_saved;
            }).catch(() => { });
    }

    // 3. Text Compression Logic
    const textBtn = document.getElementById('text-compress-btn');
    if (textBtn) {
        const pills = document.querySelectorAll('.pill');
        pills.forEach(p => {
            p.addEventListener('click', () => {
                pills.forEach(pp => pp.classList.remove('active'));
                p.classList.add('active');
            });
        });
    }
});
