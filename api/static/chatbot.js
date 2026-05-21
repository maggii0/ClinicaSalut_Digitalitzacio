/* Chatbot widget logic for ClinicaSalut booking page */

let chatMessages = [];
let chatbotOpen = true;

function showChatbot() {
  const widget = document.getElementById('chatbot-widget');
  widget.style.display = 'flex';
  widget.style.flexDirection = 'column';
  const lang = window.CSIH_LANG || 'ca';
  const welcome = (window.LABELS?.[lang]?.chatbotWelcome) ||
    'Hola! Pots descriure els teus símptomes perquè el metge pugui preparar la visita.';
  addMessage('assistant', welcome);
}

function toggleChatbot() {
  const widget = document.getElementById('chatbot-widget');
  widget.classList.toggle('collapsed');
  chatbotOpen = !widget.classList.contains('collapsed');
}

function addMessage(role, content) {
  const msgs = document.getElementById('chatbot-messages');
  const div = document.createElement('div');
  div.className = `message ${role}`;
  div.textContent = content;
  msgs.appendChild(div);
  msgs.scrollTop = msgs.scrollHeight;
  if (role !== 'system') {
    chatMessages.push({ role, content });
  }
}

function setTyping(visible) {
  document.getElementById('chatbot-typing').style.display = visible ? 'flex' : 'none';
}

async function sendMessage() {
  const input = document.getElementById('chatbot-input');
  const text = input.value.trim();
  if (!text || !window.currentCitaId) return;

  input.value = '';
  addMessage('user', text);
  setTyping(true);

  document.getElementById('chatbot-send').disabled = true;
  document.getElementById('chatbot-input').disabled = true;

  try {
    const resp = await fetch('/api/chatbot/message', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        cita_id: window.currentCitaId,
        messages: chatMessages,
        language: window.CSIH_LANG || 'ca',
      }),
    });

    const data = await resp.json();
    setTyping(false);

    if (data.has_summary) {
      // Strip the <SUMMARY> block from the visible response
      const visibleContent = data.content.replace(/<SUMMARY>[\s\S]*?<\/SUMMARY>/, '').trim();
      if (visibleContent) addMessage('assistant', visibleContent);

      const lang = window.CSIH_LANG || 'ca';
      const doneMsg = (window.LABELS?.[lang]?.chatbotDone) ||
        'Gràcies! El metge ha rebut el teu resum.';
      addMessage('assistant', doneMsg);
      document.getElementById('chatbot-input-area').style.display = 'none';
    } else {
      addMessage('assistant', data.content);
      document.getElementById('chatbot-send').disabled = false;
      document.getElementById('chatbot-input').disabled = false;
      document.getElementById('chatbot-input').focus();
    }
  } catch (err) {
    setTyping(false);
    addMessage('assistant', 'Error de connexió. Torna-ho a intentar.');
    document.getElementById('chatbot-send').disabled = false;
    document.getElementById('chatbot-input').disabled = false;
  }
}

function resetChatbot(lang) {
  chatMessages = [];
  const msgs = document.getElementById('chatbot-messages');
  msgs.innerHTML = '';
  document.getElementById('chatbot-input-area').style.display = '';
  document.getElementById('chatbot-send').disabled = false;
  document.getElementById('chatbot-input').disabled = false;
  if (window.currentCitaId) {
    const welcome = (window.LABELS?.[lang]?.chatbotWelcome) ||
      'Hola! Pots descriure els teus símptomes perquè el metge pugui preparar la visita.';
    addMessage('assistant', welcome);
  }
}

// Enter key submits (Shift+Enter for newline)
document.addEventListener('DOMContentLoaded', () => {
  const input = document.getElementById('chatbot-input');
  if (input) {
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    });
  }
});
