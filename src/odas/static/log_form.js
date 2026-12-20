// Shared logic for the "add log entry" form used on zaak and dossier pages.

function initLogForm() {
    const logForm = document.getElementById('log-form');
    const logNewBtn = document.getElementById('log-new-btn');
    if (!logForm || !logNewBtn) return;

    const logDocs = document.getElementById('log-docs');
    if (logDocs) initUpload(logDocs);

    function showLogForm() {
        logNewBtn.hidden = true;
        logForm.hidden = false;
        logForm.querySelector('textarea[name="body"]').focus();
    }
    logNewBtn.addEventListener('click', showLogForm);
    if (!logForm.hidden) showLogForm();  // validation error: form already open

    initMailFields(logForm);
    initMailFooter(logForm);
    initSendButton(logForm);
}

// Recipients belong to a message that goes out. A note or a received letter has
// none to type, so the fields hide and, disabled, stay out of the post. A
// recipient read off a sent message is a fact, not an input, and stays shown.
function initMailFields(logForm) {
    const direction = logForm.querySelector('[name="direction"]');
    const boxes = [...logForm.querySelectorAll('input[name="aan"], input[name="cc"]')]
        .filter(b => b.type !== 'hidden');
    if (!direction || !boxes.length) return;

    const update = () => {
        const uit = direction.value === 'UIT';
        boxes.forEach(b => {
            b.disabled = !uit;
            b.closest('label').hidden = !uit;
        });
    };
    direction.addEventListener('change', update);
    update();
}

// Without a recipient there is nothing to send, so the button stays off until
// Aan or Cc holds text. Only UIT goes out: a note reaches a colleague by a mention.
// The server checks the same rules on the way in.
function initSendButton(logForm) {
    const sendBtn = logForm.querySelector('.btn-send');
    if (!sendBtn) return;

    const boxes = [...logForm.querySelectorAll('[name="aan"], [name="cc"]')];
    const direction = logForm.querySelector('[name="direction"]');
    const update = () => {
        const uit = !direction || direction.value === 'UIT';
        sendBtn.hidden = !uit;
        sendBtn.disabled = !uit || !boxes.some(b => b.value.trim());
    };
    boxes.forEach(b => b.addEventListener('input', update));
    if (direction) direction.addEventListener('change', update);
    update();  // a validation error brings the typed recipients back

    const known = (logForm.dataset.known || '').split(',').filter(Boolean);
    let confirmed = false;
    sendBtn.addEventListener('click', event => {
        if (confirmed) return;
        event.preventDefault();
        confirmSend(boxes, known, () => {
            confirmed = true;
            logForm.requestSubmit(sendBtn);
        });
    });
}

// A wrong address cannot be called back, so every recipient is shown once more.
function confirmSend(boxes, known, send) {
    const dialog = document.createElement('dialog');
    dialog.className = 'send-dialog';
    const article = document.createElement('article');
    const heading = document.createElement('h3');
    heading.textContent = 'E-mail versturen aan';
    article.append(heading);
    boxes.filter(b => b.value.trim()).forEach(box => {
        const line = document.createElement('p');
        const label = document.createElement('b');
        label.textContent = box.name === 'cc' ? 'Cc: ' : 'Aan: ';
        line.append(label);
        markRecipients(box.value, known).forEach((r, i) => {
            if (i) line.append(', ');
            const span = document.createElement('span');
            span.textContent = r.text;
            if (r.unknown) {
                span.className = 'addr-unknown';
                span.title = 'niet de indiener en geen teamlid';
            }
            line.append(span);
        });
        article.append(line);
    });
    const footer = document.createElement('footer');
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'secondary';
    cancel.textContent = 'Annuleren';
    cancel.autofocus = true;
    const ok = document.createElement('button');
    ok.type = 'button';
    ok.textContent = 'Versturen';
    footer.append(cancel, ok);
    article.append(footer);
    dialog.append(article);
    document.body.append(dialog);

    dialog.addEventListener('close', () => dialog.remove());
    cancel.addEventListener('click', () => dialog.close());
    ok.addEventListener('click', () => { dialog.close(); send(); });
    dialog.showModal();
}

// The recipients as typed, each marked when it is neither the zaak's own nor a
// colleague's. A comma inside a quoted name does not split it.
function markRecipients(line, known) {
    return (line.match(/("[^"]*"|[^,])+/g) || []).map(s => s.trim()).filter(Boolean).map(text => {
        const found = text.match(/[\w.+-]+@[\w-]+(?:\.[\w-]+)+/);
        return { text, unknown: !found || !known.includes(found[0].toLowerCase()) };
    });
}

// The body with the closing line, or without it for a note. The line points the
// reader to the indiener page and the zaak address, so a colleague must not get it.
function withFooter(body, footer, direction) {
    if (direction === 'LOG') return body.replace(footer, '').replace(/\s*$/, '');
    if (body.includes(footer)) return body;
    return body.replace(/\s*$/, '') + '\n\n' + footer + '\n';
}

// The closing line the data dir offers. A filled Aan says a mail is meant, so the
// line goes in there. A person reads it, and may change or remove it, before it goes.
function initMailFooter(logForm) {
    const footer = logForm.dataset.footer;
    const aan = logForm.querySelector('[name="aan"]');
    const direction = logForm.querySelector('[name="direction"]');
    if (!footer || !aan || !direction) return;

    const body = logForm.querySelector('textarea[name="body"]');
    const update = () => {
        if (aan.value.trim()) body.value = withFooter(body.value, footer, direction.value);
    };
    aan.addEventListener('change', update);
    direction.addEventListener('change', update);
}

// Clamp long log entries; add a toggle only when the body actually overflows.
function initEntryClamp() {
    document.querySelectorAll('.log-item .entry-text').forEach(el => {
        el.classList.add('clamped');
        if (el.scrollHeight <= el.clientHeight + 4) {
            el.classList.remove('clamped');  // short entry: leave as-is
            return;
        }
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'entry-toggle';
        btn.textContent = '⌄';
        btn.title = 'Toon meer';
        btn.addEventListener('click', () => {
            const open = el.classList.toggle('expanded');
            el.classList.toggle('clamped', !open);
            btn.classList.toggle('open', open);
            btn.title = open ? 'Toon minder' : 'Toon meer';
        });
        el.after(btn);
    });
}

if (typeof module !== 'undefined') module.exports = { markRecipients, withFooter };
