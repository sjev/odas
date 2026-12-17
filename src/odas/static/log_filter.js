// The chips above the log hide a direction. The choice outlives the page.
const LOG_FILTER_KEY = 'logFilter';

// The stored list of hidden directions. Anything else reads as "hide nothing".
function parseHidden(raw, types) {
    let parsed;
    try {
        parsed = JSON.parse(raw);
    } catch (e) {
        return [];
    }
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(t => types.includes(t));
}

function storedHidden(types) {
    try {
        return parseHidden(localStorage.getItem(LOG_FILTER_KEY), types);
    } catch (e) {
        return [];  // site data blocked: show everything
    }
}

function storeHidden(hidden) {
    try {
        localStorage.setItem(LOG_FILTER_KEY, JSON.stringify(hidden));
    } catch (e) {
        // nothing to remember with; the filter still works on this page
    }
}

// Run after initEntryClamp: a hidden card has no height to measure.
function initLogFilter() {
    const list = document.getElementById('log-list');
    if (!list) return;
    const chips = Array.from(list.querySelectorAll('.log-chip'));
    const types = chips.map(c => c.dataset.type);
    let hidden = storedHidden(types);

    const apply = () => {
        let anyShown = false;
        for (const chip of chips) {
            chip.setAttribute('aria-pressed', String(!hidden.includes(chip.dataset.type)));
        }
        for (const t of types) list.classList.toggle('hide-' + t, hidden.includes(t));
        for (const group of list.querySelectorAll('.log-group')) {
            const items = Array.from(group.querySelectorAll('.log-item'));
            const shown = items.some(item => !hidden.includes(item.dataset.type));
            group.hidden = !shown;
            if (shown) anyShown = true;
        }
        list.querySelector('.log-none').hidden = anyShown;
    };

    for (const chip of chips) {
        chip.addEventListener('click', () => {
            const t = chip.dataset.type;
            hidden = hidden.includes(t) ? hidden.filter(h => h !== t) : [...hidden, t];
            storeHidden(hidden);
            apply();
        });
    }
    apply();
}

if (typeof module !== 'undefined') module.exports = { parseHidden };
