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

  function addMessage(role, text, sources = []) {
    const row = document.createElement('div');
    row.className = `message-row ${role === 'user' ? 'user-row' : 'assistant-row'}`;
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = role === 'user' ? 'You' : 'F';
    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';
    String(text).split(/\n+/).forEach(line => {
      const p = document.createElement('p');
      p.textContent = line;
      bubble.appendChild(p);
    });
    if (sources.length && role === 'assistant') {
      const p = document.createElement('p');
      p.className = 'source-list';
      p.textContent = 'Related official guides: ';
      sources.forEach((src, i) => {
        if (i) p.append(' · ');
        const a = document.createElement('a');
        a.href = src.url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        a.textContent = src.title;
        p.appendChild(a);
      });
      bubble.appendChild(p);
    }
    row.append(avatar, bubble);
    area.appendChild(row);
    area.scrollTop = area.scrollHeight;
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
