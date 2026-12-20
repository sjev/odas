// The confirm step of a mention: before the save, the person sees who gets a mail.
// A name sends mail, so the save says so out loud. The server sends the same set.

// The same rule as the server: not after a letter, digit or dot.
const HANDLE = /(?<![\p{L}\p{N}_.])@([\p{L}\p{N}_][\p{L}\p{N}_.'-]*)/gu;

// Each handle in the text once, in order, without a closing full stop.
function handlesIn(text) {
    const found = [];
    for (const match of text.matchAll(HANDLE)) {
        const name = match[1].replace(/[.'-]+$/, '');
        if (name && !found.some(f => f.toLowerCase() === name.toLowerCase())) found.push(name);
    }
    return found;
}

// The people named, each once. `@team` stands for every team member.
// An unknown handle names no one here: the server refuses it with a reason.
function recipients(text, people) {
    const found = [];
    for (const h of handlesIn(text)) {
        const key = h.toLowerCase();
        const named = key === 'team'
            ? people.filter(p => p.team)
            : people.filter(p => p.handle.toLowerCase() === key && p.handle !== 'team');
        named.forEach(p => { if (!found.includes(p)) found.push(p); });
    }
    return found;
}

function confirmMention(who, go) {
    const dialog = document.createElement('dialog');
    dialog.className = 'send-dialog';
    const article = document.createElement('article');
    const heading = document.createElement('h3');
    heading.textContent = 'Melding per e-mail aan';
    // One line each, with the address: the name says who, the address where it goes.
    const lines = who.map(p => {
        const line = document.createElement('p');
        line.textContent = p.email ? `${p.naam} <${p.email}>` : p.naam;
        return line;
    });
    const footer = document.createElement('footer');
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'secondary';
    cancel.textContent = 'Annuleren';
    cancel.autofocus = true;
    const ok = document.createElement('button');
    ok.type = 'button';
    ok.textContent = 'Opslaan en versturen';
    footer.append(cancel, ok);
    article.append(heading, ...lines, footer);
    dialog.append(article);
    document.body.append(dialog);

    dialog.addEventListener('close', () => dialog.remove());
    cancel.addEventListener('click', () => dialog.close());
    ok.addEventListener('click', () => { dialog.close(); go(); });
    dialog.showModal();
}

// Every save with a name asks: an edit tells all named people again.
function initMentionConfirm(form, url) {
    const body = form && form.querySelector('textarea[name="body"]');
    if (!body || !url) return;
    let confirmed = false;

    // Capture, and first: the upload and the draft handlers must not run before the answer.
    form.addEventListener('submit', async event => {
        if (confirmed) return;
        if (!handlesIn(body.value).length) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        const submitter = event.submitter;
        const resubmit = () => {
            confirmed = true;
            if (submitter) form.requestSubmit(submitter);
            else form.requestSubmit();
        };
        const r = await fetch(url);
        const who = recipients(body.value, r.ok ? await r.json() : []);
        if (who.length) confirmMention(who, resubmit);
        else resubmit();  // only unknown names: the server says which
    }, { capture: true });
}

if (typeof module !== 'undefined') module.exports = { handlesIn, recipients };
