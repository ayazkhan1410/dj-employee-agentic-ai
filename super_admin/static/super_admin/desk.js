(() => {
    const table = document.querySelector('#result_list');
    if (table) {
        // Keep the column names beside values when the table stacks on phones.
        const headings = [...table.tHead.rows[0].cells].map(cell =>
            cell.querySelector('.text')?.textContent.trim()
        );
        for (const row of table.tBodies[0].rows) {
            for (const cell of row.cells) {
                if (headings[cell.cellIndex] && cell.tagName === 'TD') {
                    cell.dataset.label = headings[cell.cellIndex];
                }
            }
        }
    }
    const toggle = document.querySelector('#nav-toggle');
    if (toggle) {
        const mobile = matchMedia('(max-width: 960px)');
        const setNav = (open) => {
            document.body.classList.toggle('rail-open', mobile.matches && open);
            document.body.classList.toggle('rail-hidden', !mobile.matches && !open);
            toggle.setAttribute('aria-expanded', String(open));
        };
        setNav(!mobile.matches);
        mobile.addEventListener('change', () => setNav(!mobile.matches));
        toggle.onclick = () => setNav(toggle.getAttribute('aria-expanded') !== 'true');
        document.querySelector('#scrim').onclick = () => setNav(false);

        const dialog = document.querySelector('#jump');
        const input = dialog.querySelector('input');
        const results = dialog.querySelector('.jump-results');
        const pages = [...document.querySelectorAll('#rail nav a')];
        function search() {
            const query = input.value.trim();
            const matches = [];
            const searches = [];
            for (const page of pages) {
                const label = page.textContent.trim();
                if (label.toLowerCase().includes(query.toLowerCase())) {
                    matches.push(page.cloneNode(true));
                } else if (query && page.hasAttribute('data-collection')) {
                    const link = page.cloneNode(true);
                    link.href = page.href + '?q=' + encodeURIComponent(query);
                    link.lastChild.textContent = 'Search ' + label + ' for “' + query + '”';
                    searches.push(link);
                }
            }
            results.replaceChildren(...matches, ...searches);
            if (!results.childElementCount) results.textContent = 'No matching pages';
        }
        const openSearch = () => {
            input.value = '';
            search();
            dialog.showModal();
            input.focus();
        };
        input.oninput = search;
        dialog.querySelector('button').onclick = () => dialog.close();
        document.querySelector('.quick').onclick = openSearch;
        dialog.addEventListener('keydown', (event) => {
            const links = [input, ...results.querySelectorAll('a')];
            const i = links.indexOf(document.activeElement);
            if (event.key === 'Enter' && i === 0) links[1]?.click();
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault();
                const step = event.key === 'ArrowDown' ? 1 : -1;
                links[(i + step + links.length) % links.length].focus();
            }
        });
        document.addEventListener('keydown', (event) => {
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
                event.preventDefault();
                openSearch();
            }
            if (event.key === 'Escape' && mobile.matches) setNav(false);
        });
    }
    function closeMenus(target) {
        document.querySelectorAll('details.filter[open],details.profile[open]').forEach(menu => {
            if (!menu.contains(target)) menu.open = false;
        });
    }
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') closeMenus(null);
    });
    document.addEventListener('click', event => {
        closeMenus(event.target);
        if (event.target.closest('button,a,input,label,select,textarea,td.action-checkbox') ||
            window.getSelection().toString()) return;
        const row = event.target.closest('#result_list tbody tr, .orders-panel tbody tr');
        row?.querySelector('th a')?.click();
    });
})();
