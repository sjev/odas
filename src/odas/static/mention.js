// The hint list behind `@` in a log entry. A typed name is easy to misspell, so the
// person picks one and the exact handle goes in. The server checks it again.

const NAME_CHAR = "[\\p{L}\\p{N}_.'-]";
// The `@` must not follow a letter or a dot, so an address is no mention.
const ACTIVE = new RegExp(`(?:^|[^\\p{L}\\p{N}_.])@(${NAME_CHAR}*)$`, 'u');

// The mention the caret stands in, or null: where its `@` is and what follows.
function activeQuery(text, caret) {
    const found = text.slice(0, caret).match(ACTIVE);
    if (!found) return null;
    return { start: caret - found[1].length - 1, query: found[1] };
}

// The people whose handle starts with the query, or whose name holds it.
function filterPeople(people, query) {
    const q = query.toLowerCase();
    return people.filter(p => p.handle.toLowerCase().startsWith(q) || p.naam.toLowerCase().includes(q));
}

// The text with the handle in place of the typed part, and where the caret goes.
// A space follows, unless the text already goes on with one.
function insertHandle(text, start, caret, handle) {
    const after = text.slice(caret);
    const space = /^\s/.test(after) ? '' : ' ';
    const before = text.slice(0, start) + '@' + handle + space;
    return { text: before + after, caret: before.length };
}

// The styles that decide where text wraps, copied onto the mirror below.
const MIRRORED = [
    'boxSizing', 'width', 'fontFamily', 'fontSize', 'fontWeight', 'fontStyle',
    'letterSpacing', 'lineHeight', 'textTransform', 'wordSpacing', 'tabSize', 'textIndent',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
    'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth',
];

// Where a character of the textarea sits, from the box's top left. A textarea
// does not tell, so a hidden copy that wraps the same way is measured instead.
function caretPoint(textarea, index) {
    const style = getComputedStyle(textarea);
    const mirror = document.createElement('div');
    MIRRORED.forEach(p => { mirror.style[p] = style[p]; });
    Object.assign(mirror.style, {
        position: 'absolute', visibility: 'hidden', top: '0', left: '-9999px',
        whiteSpace: 'pre-wrap', overflowWrap: 'break-word',
    });
    mirror.textContent = textarea.value.slice(0, index);
    const mark = document.createElement('span');
    mark.textContent = '\u200b';  // zero width: it marks the spot and takes no room
    mirror.append(mark);
    document.body.append(mirror);
    const point = { x: mark.offsetLeft, y: mark.offsetTop + mark.offsetHeight };
    mirror.remove();
    return point;
}

function initMention(textarea, url) {
    if (!textarea || !url) return;
    let people = null;
    let shown = [];
    let picked = 0;
    const list = document.createElement('ul');
    list.className = 'mention-list';
    list.setAttribute('role', 'listbox');
    list.hidden = true;
    document.body.append(list);

    async function load() {
        if (people === null) {
            const r = await fetch(url);
            people = r.ok ? await r.json() : [];
        }
        return people;
    }

    function close() {
        list.hidden = true;
        shown = [];
    }

    function choose(i) {
        const active = activeQuery(textarea.value, textarea.selectionStart);
        if (!active || !shown[i]) return close();
        const next = insertHandle(textarea.value, active.start, textarea.selectionStart, shown[i].handle);
        textarea.value = next.text;
        textarea.setSelectionRange(next.caret, next.caret);
        textarea.dispatchEvent(new Event('input'));  // a draft saves what is typed
        close();
        textarea.focus();
    }

    function draw() {
        list.replaceChildren(...shown.map((p, i) => {
            const item = document.createElement('li');
            item.setAttribute('role', 'option');
            item.setAttribute('aria-selected', String(i === picked));
            item.textContent = `${p.naam} `;
            const handle = document.createElement('span');
            handle.className = 'sub';
            handle.textContent = `@${p.handle}`;
            item.append(handle);
            // mousedown, not click: the textarea must keep its caret.
            item.addEventListener('mousedown', event => { event.preventDefault(); choose(i); });
            return item;
        }));
        list.hidden = shown.length === 0;
        if (!list.hidden) place();
    }

    // Under the `@`, where the eye already is; kept inside the window.
    function place() {
        const active = activeQuery(textarea.value, textarea.selectionStart);
        if (!active) return;
        const box = textarea.getBoundingClientRect();
        const point = caretPoint(textarea, active.start);
        const left = box.left + point.x - textarea.scrollLeft;
        const room = document.documentElement.clientWidth - list.offsetWidth - 8;
        list.style.left = `${window.scrollX + Math.max(8, Math.min(left, room))}px`;
        list.style.top = `${window.scrollY + box.top + point.y - textarea.scrollTop}px`;
    }

    textarea.addEventListener('input', async () => {
        const active = activeQuery(textarea.value, textarea.selectionStart);
        if (!active) return close();
        shown = filterPeople(await load(), active.query);
        picked = 0;
        draw();
    });

    textarea.addEventListener('keydown', event => {
        if (list.hidden) return;
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            const step = event.key === 'ArrowDown' ? 1 : -1;
            picked = (picked + step + shown.length) % shown.length;
            draw();
        } else if (event.key === 'Enter' || event.key === 'Tab') {
            choose(picked);
        } else if (event.key === 'Escape') {
            close();
        } else {
            return;
        }
        event.preventDefault();
    });

    textarea.addEventListener('blur', close);
}

if (typeof module !== 'undefined') module.exports = { activeQuery, filterPeople, insertHandle };
