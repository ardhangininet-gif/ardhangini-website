/* ==========================================================================
   Ardhangini — AI Chat Widget
   A floating chat button that appears on every page. Talks (text + voice)
   with visitors about Ardhangini and this website only, via /api/chatbot/message
   (server-side, powered by Google Gemini — configured in the admin panel).
   If the assistant can't resolve something urgent, it offers a one-tap
   WhatsApp handoff to the studio's own number.
   ========================================================================== */
(function () {
  let BOT_NAME = 'Ardhangini Assistant';
  let BOT_GENDER = 'female';
  let WELCOME_MESSAGE = "Hi! I'm Ardhangini Assistant. Ask me anything about Ardhangini — packages, pricing, gallery, or how to book.";
  let WHATSAPP_NUMBER = '';
  let HISTORY = [];
  let listening = false;
  let voiceReplyEnabled = false;
  let recognition = null;

  function escapeHTML(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  function buildWidgetDOM() {
    const wrap = document.createElement('div');
    wrap.id = 'ardhangini-chat-widget';
    wrap.innerHTML = `
      <button id="chat-toggle-btn" aria-label="Chat with us" style="position:fixed; bottom:22px; right:22px; z-index:9999; width:58px; height:58px; border-radius:50%; background:var(--color-maroon-800,#63101c); color:#f7f1e4; border:none; box-shadow:0 6px 20px rgba(0,0,0,.25); cursor:pointer; display:flex; align-items:center; justify-content:center;">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 11.5a8.38 8.38 0 0 1-8.94 8.37 8.5 8.5 0 0 1-3.86-.9L3 20l1.05-3.16A8.38 8.38 0 0 1 12 3.13a8.5 8.5 0 0 1 9 8.37z"/></svg>
      </button>
      <div id="chat-panel" style="display:none; position:fixed; bottom:90px; right:22px; z-index:9999; width:min(360px,90vw); height:min(520px,70vh); background:#fdfaf4; border-radius:16px; box-shadow:0 14px 40px rgba(0,0,0,.3); overflow:hidden; flex-direction:column; font-family:'Poppins',sans-serif;">
        <div style="background:var(--color-maroon-800,#63101c); color:#f7f1e4; padding:14px 16px; display:flex; align-items:center; justify-content:space-between;">
          <div style="display:flex; align-items:center; gap:8px;">
            <span style="font-weight:600;" id="chat-bot-name">Ardhangini Assistant</span>
          </div>
          <button id="chat-close-btn" aria-label="Close chat" style="background:none; border:none; color:#f7f1e4; cursor:pointer;">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
        </div>
        <div id="chat-messages" style="flex:1; overflow-y:auto; padding:14px; display:flex; flex-direction:column; gap:10px; font-size:14px;"></div>
        <div id="chat-whatsapp-cta" style="display:none; padding:0 14px 10px;">
          <a id="chat-whatsapp-link" href="#" target="_blank" rel="noopener" style="display:block; text-align:center; background:#25D366; color:#fff; padding:10px; border-radius:24px; font-weight:500; text-decoration:none; font-size:13px;">Message us on WhatsApp</a>
        </div>
        <div style="padding:10px 12px; border-top:1px solid #efe4cf; display:flex; gap:8px; align-items:center;">
          <button id="chat-mic-btn" aria-label="Speak your message" style="flex-shrink:0; width:36px; height:36px; border-radius:50%; border:1px solid #efe4cf; background:#fff; cursor:pointer; display:flex; align-items:center; justify-content:center;">
            <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v4"/></svg>
          </button>
          <input id="chat-text-input" type="text" placeholder="Type your message…" style="flex:1; min-width:0; border:1px solid #efe4cf; border-radius:20px; padding:9px 14px; font-size:14px; outline:none;">
          <button id="chat-send-btn" aria-label="Send" style="flex-shrink:0; width:36px; height:36px; border-radius:50%; border:none; background:var(--color-gold-500,#c1972f); color:#4a0812; cursor:pointer; display:flex; align-items:center; justify-content:center;">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M2 21l21-9L2 3v7l15 2-15 2z"/></svg>
          </button>
        </div>
      </div>
    `;
    document.body.appendChild(wrap);
  }

  function addMessage(role, text) {
    const messages = document.getElementById('chat-messages');
    const bubble = document.createElement('div');
    const isUser = role === 'user';
    bubble.style.cssText = `max-width:85%; padding:9px 13px; border-radius:14px; line-height:1.45; white-space:pre-wrap; align-self:${isUser ? 'flex-end' : 'flex-start'}; background:${isUser ? 'var(--color-maroon-800,#63101c)' : '#f7f1e4'}; color:${isUser ? '#f7f1e4' : '#241512'};`;
    bubble.textContent = text;
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
  }

  function addTyping() {
    const messages = document.getElementById('chat-messages');
    const bubble = document.createElement('div');
    bubble.id = 'chat-typing-indicator';
    bubble.style.cssText = 'align-self:flex-start; padding:9px 13px; border-radius:14px; background:#f7f1e4; color:#6b5850; font-size:13px;';
    bubble.textContent = '…';
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
  }

  function removeTyping() {
    const el = document.getElementById('chat-typing-indicator');
    if (el) el.remove();
  }

  function speak(text) {
    if (!voiceReplyEnabled || !window.speechSynthesis) return;
    try {
      const utter = new SpeechSynthesisUtterance(text);
      utter.pitch = BOT_GENDER === 'male' ? 0.85 : (BOT_GENDER === 'female' ? 1.15 : 1.0);
      utter.rate = 1.0;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utter);
    } catch (e) { /* speech synthesis unsupported — ignore */ }
  }

  function showWhatsAppCta(conversationSummary) {
    const cta = document.getElementById('chat-whatsapp-cta');
    const link = document.getElementById('chat-whatsapp-link');
    if (!WHATSAPP_NUMBER) return;
    const text = encodeURIComponent(
      "Hi Ardhangini, I need urgent help. Here's what I told your chat assistant:\n" + conversationSummary
    );
    link.href = 'https://wa.me/' + WHATSAPP_NUMBER + '?text=' + text;
    cta.style.display = 'block';
  }

  function sendMessage(text) {
    text = text.trim();
    if (!text) return;
    addMessage('user', text);
    HISTORY.push({ role: 'user', text: text });
    document.getElementById('chat-text-input').value = '';
    addTyping();

    fetch((window.ARDHANGINI_API_BASE || '') + '/api/chatbot/message', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, history: HISTORY.slice(0, -1) }),
    })
      .then(res => res.json().then(data => ({ ok: res.ok, data })))
      .then(({ ok, data }) => {
        removeTyping();
        if (!ok || !data.ok) {
          const err = (data && data.error) || "Sorry, I couldn't respond right now. Please try again in a moment.";
          addMessage('assistant', err);
          return;
        }
        addMessage('assistant', data.reply);
        HISTORY.push({ role: 'assistant', text: data.reply });
        speak(data.reply);
        if (data.escalate) {
          showWhatsAppCta(text);
        }
      })
      .catch(() => {
        removeTyping();
        addMessage('assistant', "Sorry, I couldn't reach the assistant. Please check your connection or contact us directly.");
      });
  }

  function initVoiceInput() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const micBtn = document.getElementById('chat-mic-btn');
    if (!SpeechRecognition) {
      micBtn.style.display = 'none';
      return;
    }
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onresult = function (event) {
      const transcript = event.results[0][0].transcript;
      voiceReplyEnabled = true; // if they spoke, read the reply back too
      sendMessage(transcript);
    };
    recognition.onend = function () {
      listening = false;
      micBtn.style.background = '#fff';
    };
    recognition.onerror = function () {
      listening = false;
      micBtn.style.background = '#fff';
    };

    micBtn.addEventListener('click', function () {
      if (listening) {
        recognition.stop();
        return;
      }
      try {
        recognition.lang = (navigator.language || 'en-US');
        recognition.start();
        listening = true;
        micBtn.style.background = 'var(--color-gold-300,#e6cd94)';
      } catch (e) { /* already started or unsupported — ignore */ }
    });
  }

  function initWidget() {
    buildWidgetDOM();

    const toggleBtn = document.getElementById('chat-toggle-btn');
    const panel = document.getElementById('chat-panel');
    const closeBtn = document.getElementById('chat-close-btn');
    const sendBtn = document.getElementById('chat-send-btn');
    const input = document.getElementById('chat-text-input');

    let opened = false;
    toggleBtn.addEventListener('click', function () {
      opened = !opened;
      panel.style.display = opened ? 'flex' : 'none';
      if (opened && document.getElementById('chat-messages').children.length === 0) {
        addMessage('assistant', WELCOME_MESSAGE);
      }
    });
    closeBtn.addEventListener('click', function () {
      opened = false;
      panel.style.display = 'none';
    });
    sendBtn.addEventListener('click', function () { sendMessage(input.value); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); sendMessage(input.value); }
    });

    initVoiceInput();
  }

  fetch((window.ARDHANGINI_API_BASE || '') + '/api/chatbot/config')
    .then(function (res) { return res.ok ? res.json() : Promise.reject(res); })
    .then(function (cfg) {
      if (!cfg || !cfg.enabled) return; // chatbot disabled or not configured — no widget shown
      BOT_NAME = cfg.name || BOT_NAME;
      BOT_GENDER = cfg.gender || BOT_GENDER;
      WELCOME_MESSAGE = cfg.welcome_message || WELCOME_MESSAGE;
      WHATSAPP_NUMBER = cfg.whatsapp_number || '';
      initWidget();
      const nameEl = document.getElementById('chat-bot-name');
      if (nameEl) nameEl.textContent = BOT_NAME;
    })
    .catch(function () { /* backend offline — no widget shown */ });
})();
