// The chips above the log hide a direction. The choice outlives the page.
// Needs filter_store.js.
const LOG_FILTER_KEY = 'logFilter';

// Run after initEntryClamp: a hidden card has no height to measure.
function initLogFilter() {
    const list = document.getElementById('log-list');
    if (!list) return;
    const chips = Array.from(list.querySelectorAll('.filter-chip'));
    const types = chips.map(c => c.dataset.type);
    let hidden = storedHidden(LOG_FILTER_KEY);

    const apply = () => {
        for (const chip of chips) {
            chip.setAttribute('aria-pressed', String(!hidden.includes(chip.dataset.type)));
        }
        for (const t of types) list.classList.toggle('hide-' + t, hidden.includes(t));
        const items = Array.from(list.querySelectorAll('.log-item'));
        const anyShown = items.some(item => !hidden.includes(item.dataset.type));
        list.querySelector('.log-none').hidden = anyShown;
    };

    for (const chip of chips) {
        chip.addEventListener('click', () => {
            const t = chip.dataset.type;
            hidden = hidden.includes(t) ? hidden.filter(h => h !== t) : [...hidden, t];
            storeHidden(LOG_FILTER_KEY, hidden);
            apply();
        });
    }
    apply();
}
