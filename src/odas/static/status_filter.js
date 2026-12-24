// The badges above the case list hide a status. The choice outlives the page.
// Needs filter_store.js.
const STATUS_FILTER_KEY = 'statusFilter';

// A status without a badge here always shows: a person has no way to bring it back.
function isHidden(status, offered, hidden) {
    return offered.includes(status) && hidden.includes(status);
}

function toggled(hidden, status) {
    return hidden.includes(status) ? hidden.filter(h => h !== status) : [...hidden, status];
}

function initStatusFilter() {
    const box = document.getElementById('status-chips');
    if (!box) return;
    const chips = Array.from(box.querySelectorAll('.filter-chip'));
    const offered = chips.map(c => c.dataset.status);
    const rows = Array.from(document.querySelectorAll('.zaak-row'));
    let hidden = storedHidden(STATUS_FILTER_KEY);

    const apply = () => {
        for (const chip of chips) {
            chip.setAttribute('aria-pressed', String(!hidden.includes(chip.dataset.status)));
        }
        for (const row of rows) row.hidden = isHidden(row.dataset.status, offered, hidden);
        document.getElementById('status-none').hidden = rows.some(row => !row.hidden);
    };

    for (const chip of chips) {
        chip.addEventListener('click', () => {
            hidden = toggled(hidden, chip.dataset.status);
            storeHidden(STATUS_FILTER_KEY, hidden);
            apply();
        });
    }
    apply();
}

if (typeof module !== 'undefined') module.exports = { isHidden, toggled };
