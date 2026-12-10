const panels = {};
async function request(path, body, form = false) {
    const response = await fetch(path, {method: 'POST', headers: form ? {} : {'Content-Type': 'application/json'}, body: form ? body : JSON.stringify(body)});
    if (!response.ok) {
        const error = await response.json();
        throw new Error(typeof error.detail === 'string' ? error.detail : 'Check the entered values.');
    }
    return response;
}
function showIssues(target, issues) {
    target.replaceChildren();
    for (const issue of issues.length ? issues : ['No issues found by the current rules.']) {
        const li = document.createElement('li');
        li.textContent = issue;
        target.append(li);
    }
}
function addRow(panel, item = {}) {
    const row = panel.querySelector('tbody').insertRow();
    for (const field of ['sku', 'description', 'quantity', 'hs_code', 'unit', 'unit_price', 'amount', 'net_weight_kg', 'gross_weight_kg', 'country_of_origin']) {
        const input = document.createElement('input');
        input.dataset.item = field;
        input.setAttribute('aria-label', field);
        if (['quantity', 'unit_price', 'amount', 'net_weight_kg', 'gross_weight_kg'].includes(field)) { input.type = 'number'; input.min = '0'; input.step = 'any'; }
        input.value = item[field] ?? '';
        row.insertCell().append(input);
    }
    const remove = document.createElement('button');
    remove.textContent = '×';
    remove.setAttribute('aria-label', 'Remove item');
    remove.onclick = () => row.remove();
    row.insertCell().append(remove);
}
function readPanel(panel) {
    const result = {items: []};
    for (const input of panel.querySelectorAll('[data-field]')) {
        result[input.dataset.field] = input.type === 'number' ? input.value || null : input.value;
    }
    for (const row of panel.querySelectorAll('tbody tr')) {
        const item = {};
        for (const input of row.querySelectorAll('input')) item[input.dataset.item] = input.type === 'number' ? input.value || null : input.value;
        result.items.push(item);
    }
    return result;
}
function createPanel(key, title) {
    const panel = document.querySelector('#panel').content.firstElementChild.cloneNode(true);
    panels[key] = panel;
    panel.querySelector('h2').textContent = title;
    document.querySelector('#documents').append(panel);
    const status = panel.querySelector('.status');
    panel.addEventListener('input', () => document.querySelector('#comparison').replaceChildren());
    panel.addEventListener('click', event => {
        if (event.target.closest('.add, tbody button')) document.querySelector('#comparison').replaceChildren();
    });
    const editor = panel.querySelector('.editor');
    panel.querySelector('form').onsubmit = async event => {
        event.preventDefault();
        const button = event.currentTarget.querySelector('button');
        const data = new FormData();
        data.append('file', panel.querySelector('input[type=file]').files[0]);
        data.append('mode', document.querySelector('#mode').value);
        button.disabled = true;
        editor.hidden = true;
        document.querySelector('#comparison').replaceChildren();
        status.textContent = 'Extracting document…';
        try {
            const result = await (await request('/api/extract', data, true)).json();
            for (const input of panel.querySelectorAll('[data-field]')) input.value = result.document[input.dataset.field] ?? '';
            panel.querySelector('tbody').replaceChildren();
            result.document.items.forEach(item => addRow(panel, item));
            // Use textContent, never HTML, for untrusted extracted text.
            panel.querySelector('pre').textContent = result.source_text;
            showIssues(panel.querySelector('.issues'), result.issues);
            editor.hidden = false;
            status.textContent = 'Extraction complete. Review the fields below.';
        } catch (error) { status.textContent = error.message; }
        finally { button.disabled = false; }
    };
    panel.querySelector('.add').onclick = () => addRow(panel);
    panel.querySelector('.validate').onclick = async () => {
        try { showIssues(panel.querySelector('.issues'), (await (await request('/api/validate', readPanel(panel))).json()).issues); status.textContent = 'Validation complete.'; }
        catch (error) { status.textContent = error.message; }
    };
    for (const button of panel.querySelectorAll('[data-format]')) button.onclick = async () => {
        try {
            const fmt = button.dataset.format;
            const response = await request(`/api/export/${fmt}`, readPanel(panel));
            const url = URL.createObjectURL(await response.blob());
            const link = document.createElement('a'); link.href = url; link.download = `${key}.${fmt}`; link.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) { status.textContent = error.message; }
    };
}
createPanel('invoice', 'Commercial invoice');
createPanel('packing', 'Packing list / second document');
document.querySelector('#compare').onclick = async () => {
    const target = document.querySelector('#comparison');
    if (Object.values(panels).some(panel => panel.querySelector('.editor').hidden)) { showIssues(target, ['Extract both documents first.']); return; }
    try { showIssues(target, (await (await request('/api/compare', {invoice: readPanel(panels.invoice), packing: readPanel(panels.packing)})).json()).issues); }
    catch (error) { showIssues(target, [error.message]); }
};
