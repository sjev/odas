// What a person hid with filter chips, kept in this browser under one key per filter.

// The stored list of hidden values. Anything else reads as "hide nothing".
function parseHidden(raw) {
    let parsed;
    try {
        parsed = JSON.parse(raw);
    } catch (e) {
        return [];
    }
    return Array.isArray(parsed) ? parsed : [];
}

function storedHidden(key) {
    try {
        return parseHidden(localStorage.getItem(key));
    } catch (e) {
        return [];  // site data blocked: show everything
    }
}

function storeHidden(key, hidden) {
    try {
        localStorage.setItem(key, JSON.stringify(hidden));
    } catch (e) {
        // nothing to remember with; the filter still works on this page
    }
}

if (typeof module !== 'undefined') module.exports = { parseHidden };
