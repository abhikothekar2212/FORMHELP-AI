const languageSelect = document.getElementById('language');
if (languageSelect) {
  languageSelect.addEventListener('change', () => {
    const lang = languageSelect.value;
    document.querySelectorAll('[data-' + lang + ']').forEach(el => { el.innerHTML = el.getAttribute('data-' + lang); });
    document.documentElement.lang = lang;
    const input = document.getElementById('serviceSearch');
    if (input) input.placeholder = ({en:'What service are you looking for?',hi:'आप कौन सी सेवा खोज रहे हैं?',mr:'तुम्ही कोणती सेवा शोधत आहात?'})[lang];
  });
}
