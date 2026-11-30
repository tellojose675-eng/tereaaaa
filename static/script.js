// ── Configuración de agentes ────────────────────────────────────────────────
const AGENT_INFO = {
  agente1: {
    label:   "Agente 1: ImportBot – Asistente de Ventas",
    desc:    "Consultas sobre productos, precios, cotizaciones y envíos a todo el Perú.",
    saludo:  "¡Hola! 👋 Soy ImportBot, el Asistente de Ventas de Yumar Importaciones.\n\nEstoy aquí para ayudarte con:\n• 📋 Catálogo de productos (20 SKUs disponibles)\n• 💰 Precios y cotizaciones\n• 🚚 Envíos a todo el Perú\n• 🔍 Búsqueda por categoría o marca\n\n¿En qué te puedo ayudar hoy?",
  },
  agente2: {
    label:   "Agente 2: StockBot – Agente de Inventario",
    desc:    "Consultas sobre stock disponible, SKUs, alertas de inventario y movimientos.",
    saludo:  "¡Hola! 👋 Soy StockBot, el Agente de Inventario de Yumar Importaciones.\n\nEstoy aquí para ayudarte con:\n• 📦 Consultas de stock disponible\n• 🔍 Búsqueda por SKU o código de producto\n• ⚠️ Alertas de productos con stock bajo\n• 📊 Movimientos y reportes de almacén\n\n¿Qué necesitas consultar hoy?",
  },
};

// ── Estado global ───────────────────────────────────────────────────────────
const SESSION_KEY = "yumar_session_id";

function getOrCreateSessionId() {
  let id = sessionStorage.getItem(SESSION_KEY);
  if (!id) { id = crypto.randomUUID(); sessionStorage.setItem(SESSION_KEY, id); }
  return id;
}

let sessionId    = getOrCreateSessionId();
let currentAgent = "agente1";

// ── DOM refs ────────────────────────────────────────────────────────────────
const chatBox         = document.getElementById("chatBox");
const messageInput    = document.getElementById("messageInput");
const sendBtn         = document.getElementById("sendBtn");
const agentSelect     = document.getElementById("agentSelect");
const newChatBtn      = document.getElementById("newChatBtn");
const agentInfoBar    = document.getElementById("agentInfoBar");
const agentInfoName   = document.getElementById("agentInfoName");
const agentInfoDesc   = document.getElementById("agentInfoDesc");
const historyPanel    = document.getElementById("historyPanel");
const historyList     = document.getElementById("historyList");
const historyClose    = document.getElementById("historyClose");
const historyToggleBtn= document.getElementById("historyToggleBtn");

// ── Agent info bar ───────────────────────────────────────────────────────────
function updateAgentInfo() {
  const info = AGENT_INFO[currentAgent];
  agentInfoName.textContent = info.label;
  agentInfoDesc.textContent = info.desc;
}

agentSelect.addEventListener("change", () => {
  currentAgent = agentSelect.value;
  updateAgentInfo();
  showWelcome();
  if (historyPanel.style.display !== "none") loadSessions();
  messageInput.focus();
});

// ── Historial toggle ─────────────────────────────────────────────────────────
historyToggleBtn.addEventListener("click", () => {
  const open = historyPanel.style.display === "none";
  historyPanel.style.display = open ? "" : "none";
  historyToggleBtn.textContent = open ? "📋 Ocultar historial" : "📋 Ver historial";
  if (open) loadSessions();
});

historyClose.addEventListener("click", () => {
  historyPanel.style.display = "none";
  historyToggleBtn.textContent = "📋 Ver historial";
});

// ── Bubbles ───────────────────────────────────────────────────────────────────
function appendBubble(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
  return div;
}

// ── Send ──────────────────────────────────────────────────────────────────────
async function sendMessage() {
  const text = messageInput.value.trim();
  if (!text) return;

  messageInput.value = "";
  sendBtn.disabled = true;
  appendBubble("user", text);

  const typingDiv = document.createElement("div");
  typingDiv.className = "msg typing";
  typingDiv.textContent = "Escribiendo…";
  chatBox.appendChild(typingDiv);
  chatBox.scrollTop = chatBox.scrollHeight;

  try {
    const res  = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ agent: currentAgent, message: text, session_id: sessionId }),
    });
    const data = await res.json();
    typingDiv.remove();
    appendBubble("bot", data.reply || data.error || "Sin respuesta");
    if (historyPanel.style.display !== "none") loadSessions();
  } catch {
    typingDiv.remove();
    appendBubble("bot", "Error de conexión con el servidor.");
  } finally {
    sendBtn.disabled = false;
    messageInput.focus();
  }
}

sendBtn.addEventListener("click", sendMessage);
messageInput.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});

// ── Nueva conversación ────────────────────────────────────────────────────────
newChatBtn.addEventListener("click", async () => {
  await fetch("/api/reset", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ agent: currentAgent, session_id: sessionId }),
  });
  sessionId = crypto.randomUUID();
  sessionStorage.setItem(SESSION_KEY, sessionId);
  showWelcome();
  if (historyPanel.style.display !== "none") loadSessions();
  messageInput.focus();
});

// ── Historial ─────────────────────────────────────────────────────────────────
async function loadSessions() {
  historyList.innerHTML = "<p class='history-empty'>Cargando…</p>";
  try {
    const res  = await fetch(`/api/sessions?agent=${currentAgent}`);
    const data = await res.json();
    renderSessions(data.sessions || []);
  } catch {
    historyList.innerHTML = "<p class='history-empty'>Error al cargar.</p>";
  }
}

function renderSessions(sessions) {
  if (!sessions.length) {
    historyList.innerHTML = "<p class='history-empty'>Sin conversaciones guardadas aún.</p>";
    return;
  }
  historyList.innerHTML = "";
  sessions.forEach(s => {
    const item = document.createElement("div");
    item.className = "history-item" + (s.session_id === sessionId ? " active" : "");

    const preview = document.createElement("div");
    preview.className = "history-preview";
    preview.textContent = s.primer_mensaje
      ? (s.primer_mensaje.length > 50 ? s.primer_mensaje.slice(0, 50) + "…" : s.primer_mensaje)
      : "(sin mensajes)";

    const meta = document.createElement("div");
    meta.className = "history-meta";
    meta.textContent = `${s.inicio ? s.inicio.slice(0, 16) : ""}  ·  ${s.total_mensajes} mensajes`;

    item.appendChild(preview);
    item.appendChild(meta);
    item.addEventListener("click", () => loadSessionHistory(s.session_id, item));
    historyList.appendChild(item);
  });
}

async function loadSessionHistory(sid, el) {
  document.querySelectorAll(".history-item").forEach(i => i.classList.remove("active"));
  el.classList.add("active");
  sessionId = sid;
  sessionStorage.setItem(SESSION_KEY, sid);
  chatBox.innerHTML = "";
  try {
    const res  = await fetch(`/api/history?agent=${currentAgent}&session_id=${sid}`);
    const data = await res.json();
    (data.messages || []).forEach(m => appendBubble(m.rol === "user" ? "user" : "bot", m.mensaje));
  } catch {
    appendBubble("bot", "Error al cargar la conversación.");
  }
}

// ── Init ───────────────────────────────────────────────────────────────────────
updateAgentInfo();
showWelcome();
messageInput.focus();

function showWelcome() {
  chatBox.innerHTML = "";
  appendBubble("bot", AGENT_INFO[currentAgent].saludo);
}
