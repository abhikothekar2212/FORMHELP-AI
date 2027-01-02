(() => {
  const form = document.getElementById('chatForm');
  const input = document.getElementById('chatInput');
  const send = document.getElementById('sendButton');
  const area = document.getElementById('chatMessages');
  const suggestions = document.getElementById('suggestions');
  const clear = document.getElementById('clearChat');

  // Store only completed turns. A failed request must never become context
  // for the next question, and the current question is sent exactly once.
  let history = [];

  // Render a safe, readable subset of Markdown returned by the assistant.
  // All user/model text is inserted with textContent; only generated DOM is used.
  function inlineFormat(text, parent) {
    const pattern = /(\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))/g;
    let last = 0, match;
    while ((match = pattern.exec(text)) !== null) {
      if (match.index > last) parent.append(document.createTextNode(text.slice(last, match.index)));
      if (match[2] !== undefined) {
        const strong = document.createElement('strong'); strong.textContent = match[2]; parent.append(strong);
      } else if (match[3] !== undefined) {
        const em = document.createElement('em'); em.textContent = match[3]; parent.append(em);
      } else if (match[4] !== undefined) {
        const code = document.createElement('code'); code.textContent = match[4]; parent.append(code);
      } else {
        const a = document.createElement('a'); a.textContent = match[5]; a.href = match[6];
        a.target = '_blank'; a.rel = 'noopener noreferrer'; parent.append(a);
      }
      last = pattern.lastIndex;
    }
    if (last < text.length) parent.append(document.createTextNode(text.slice(last)));
  }

  function splitTableRow(line) {
    return line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(cell => cell.trim());
  }

  function renderAnswer(text, bubble) {
    // Normalize common escaped separators from model output and remove code-fence wrappers.
    const source = String(text || '').replace(/\\\|/g, '|').replace(/\\\-/g, '-').replace(/```(?:markdown|md)?\s*/gi, '').replace(/```/g, '');
    const lines = source.split(/\r?\n/);
    let i = 0, list = null;
    const closeList = () => { if (list) { bubble.append(list); list = null; } };
    while (i < lines.length) {
      const raw = lines[i], line = raw.trim();
      if (!line) { closeList(); i++; continue; }
      if (/^\|?\s*:?-{3,}/.test(line) && line.includes('|')) { i++; continue; }
      // Markdown table: header row followed by a separator row.
      if (line.includes('|') && i + 1 < lines.length && /^\s*\|?\s*:?-{3,}/.test(lines[i + 1].trim())) {
        closeList();
        const table = document.createElement('table'); table.className = 'answer-table';
        const head = document.createElement('thead'), hr = document.createElement('tr');
        splitTableRow(raw).forEach(value => { const th=document.createElement('th'); inlineFormat(value, th); hr.append(th); });
        head.append(hr); table.append(head); i += 2;
        const body = document.createElement('tbody');
        while (i < lines.length && lines[i].trim().includes('|')) {
          const tr=document.createElement('tr');
          splitTableRow(lines[i]).forEach(value => { const td=document.createElement('td'); inlineFormat(value, td); tr.append(td); });
          body.append(tr); i++;
        }
        table.append(body); const wrap=document.createElement('div'); wrap.className='answer-table-wrap'; wrap.append(table); bubble.append(wrap); continue;
      }
      const heading = line.match(/^(#{1,3})\s+(.+)$/);
      if (heading) { closeList(); const h=document.createElement(heading[1].length===1?'h3':heading[1].length===2?'h4':'h5'); inlineFormat(heading[2],h); bubble.append(h); i++; continue; }
      if (/^(---+|___+|\*\*\*+)$/.test(line)) { closeList(); const hr=document.createElement('hr'); bubble.append(hr); i++; continue; }
      const bullet = line.match(/^(?:[-*+] |\[([ xX])\] )(.*)$/);
      const numbered = line.match(/^\d+[.)]\s+(.+)$/);
      if (bullet || numbered) {
        const ordered=!!numbered, tag=ordered?'ol':'ul';
        if (!list || list.tagName.toLowerCase()!==tag) { closeList(); list=document.createElement(tag); }
        const li=document.createElement('li');
        if (bullet && bullet[1] !== undefined) { const mark=document.createElement('span'); mark.className='answer-check'; mark.textContent=bullet[1].trim()?'✓':'○'; li.append(mark); inlineFormat(bullet[2],li); }
        else inlineFormat(ordered?numbered[1]:bullet[2],li);
        list.append(li); i++; continue;
      }
      closeList();
      const p=document.createElement('p'); inlineFormat(line,p); bubble.append(p); i++;
    }
    closeList();
  }

  function addMessage(role, text, sources = []) {
    const row = document.createElement('div');
    row.className = `message-row ${role === 'user' ? 'user-row' : 'assistant-row'}`;
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar'; avatar.textContent = role === 'user' ? 'You' : 'F';
    const bubble = document.createElement('div'); bubble.className = 'message-bubble';
    if (role === 'assistant') renderAnswer(text, bubble);
    else { const p=document.createElement('p'); p.textContent=String(text); bubble.append(p); }
    if (sources.length && role === 'assistant') {
      const sourceBox=document.createElement('div'); sourceBox.className='source-list';
      const label=document.createElement('strong'); label.textContent='Official resources'; sourceBox.append(label);
      const links=document.createElement('div'); links.className='source-links';
      sources.forEach(src => {
        const a=document.createElement('a'); a.href=src.url; a.target='_blank'; a.rel='noopener noreferrer';
        a.textContent=src.title; a.className='source-link'; links.append(a);
      });
      sourceBox.append(links); bubble.append(sourceBox);
    }
    row.append(avatar,bubble); area.append(row); area.scrollTop=area.scrollHeight;
  }

  function setBusy(busy) {
    send.disabled = busy;
    send.textContent = busy ? '…' : '➤';
    input.disabled = busy;
  }

  async function submitQuestion(question) {
    const text = (question || '').trim();
    if (!text || send.disabled) return;

    addMessage('user', text);
    input.value = '';
    input.style.height = 'auto';
    suggestions.hidden = true;
    setBusy(true);

    const typing = document.createElement('div');
    typing.className = 'typing';
    typing.textContent = 'FORMHELP AI is preparing an answer…';
    area.appendChild(typing);
    area.scrollTop = area.scrollHeight;

    try {
      // Send only earlier, successfully completed turns. The current message
      // is provided separately as `message` and is not duplicated in history.
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, history: history.slice(-6), language: localStorage.getItem('formhelp_language') || 'en' })
      });
      const data = await response.json();
      typing.remove();
      if (response.status === 401) { window.location.href = data.login_url || '/login?next=%2Fassistant'; return; }
      if (!response.ok) throw new Error(data.error || 'The request could not be completed.');

      addMessage('assistant', data.answer, data.sources || []);
      history.push({ role: 'user', content: text }, { role: 'assistant', content: data.answer });
      history = history.slice(-6);
    } catch (err) {
      typing.remove();
      addMessage('assistant', err.message || 'Something went wrong. Please try again.');
      // Failed requests are deliberately not added to history.
    } finally {
      setBusy(false);
      input.focus();
    }
  }

  form.addEventListener('submit', e => {
    e.preventDefault();
    submitQuestion(input.value);
  });
  input.addEventListener('input', () => {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 110) + 'px';
  });
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  suggestions.querySelectorAll('button').forEach(btn => {
    btn.addEventListener('click', () => submitQuestion(btn.textContent));
  });
  clear.addEventListener('click', () => {
    history = [];
    area.innerHTML = '';
    suggestions.hidden = false;
    addMessage('assistant', "Namaste! I'm FORMHELP AI. What government service would you like help understanding?");
    input.focus();
  });
})();
