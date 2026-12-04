import os
from pathlib import Path
from threading import Lock
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from local_agents import get_local_reply
from database import init_db, save_message, get_history, get_all_sessions

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=str(BASE_DIR / "static"), static_url_path="/static")

# Inicializar base de datos al arrancar
init_db()

FOUNDRY_PROJECT_ENDPOINT = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "").strip()

AGENTS = {
    "agente1": os.environ.get("AGENT_1_NAME", "AsistentedeVentas01"),
    "agente2": os.environ.get("AGENT_2_NAME", "AgentedeInventario01"),
}

LOCAL_FALLBACK = os.environ.get("LOCAL_FALLBACK", "true").lower() == "true"

_project_client = None
_project_lock = Lock()

# Estado conversacional independiente por (session_id, agent_key)
_conversations: dict[tuple[str, str], dict] = {}
_conversations_lock = Lock()


def _has_vercel_azure_creds() -> bool:
    return bool(
        os.environ.get("AZURE_CLIENT_ID")
        and os.environ.get("AZURE_TENANT_ID")
        and os.environ.get("AZURE_CLIENT_SECRET")
    )


def _get_foundry_project():
    """Inicializa AIProjectClient de forma segura bajo demanda."""
    global _project_client
    if not FOUNDRY_PROJECT_ENDPOINT:
        return None
    if os.environ.get("VERCEL") and not _has_vercel_azure_creds():
        return None
    with _project_lock:
        if _project_client is None:
            from azure.identity import DefaultAzureCredential
            from azure.ai.projects import AIProjectClient

            _project_client = AIProjectClient(
                endpoint=FOUNDRY_PROJECT_ENDPOINT,
                credential=DefaultAzureCredential(),
            )
    return _project_client


def _get_conversation_state(session_id: str, agent_key: str) -> dict:
    with _conversations_lock:
        state = _conversations.get((session_id, agent_key))
        if state is None:
            prior_user_msgs = [
                m["mensaje"]
                for m in get_history(session_id, agent_key)
                if m.get("rol") == "user"
            ]
            state = {
                "previous_response_id": None,
                "user_questions": prior_user_msgs,
                "last_product": None,
                "last_qty": None,
                "last_zone": None,
            }
            _conversations[(session_id, agent_key)] = state
        return state


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "local_fallback": LOCAL_FALLBACK})


@app.post("/api/reset")
def reset_conversation():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")
    session_id = str(data.get("session_id") or "default").strip() or "default"

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    with _conversations_lock:
        _conversations.pop((session_id, agent_key), None)

    return jsonify({"status": "ok"})


@app.post("/api/chat")
def chat():
    data = request.get_json(silent=True) or {}
    agent_key = data.get("agent")
    message = data.get("message")
    session_id = str(data.get("session_id") or "default").strip() or "default"

    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Mensaje no válido"}), 400

    clean_message = message.strip()
    state = _get_conversation_state(session_id, agent_key)

    # Guardar mensaje del usuario en historial
    save_message(session_id, agent_key, "user", clean_message)

    project = _get_foundry_project()
    if project is not None:
        try:
            client = project.get_openai_client(
                agent_name=AGENTS[agent_key]
            )

            kwargs = {"input": clean_message}
            if state.get("previous_response_id"):
                kwargs["previous_response_id"] = state["previous_response_id"]

            response = client.responses.create(**kwargs)
            state["previous_response_id"] = getattr(response, "id", None)
            state["user_questions"].append(clean_message)
            reply = response.output_text or "Sin respuesta"

            # Guardar respuesta del bot en historial
            save_message(session_id, agent_key, "bot", reply)

            return jsonify({"reply": reply})

        except Exception:
            app.logger.exception("Error al consultar Foundry")

    if LOCAL_FALLBACK:
        reply = get_local_reply(agent_key, clean_message, state)
        # Guardar respuesta local en historial
        save_message(session_id, agent_key, "bot", reply)
        return jsonify({
            "reply": reply,
            "mode": "local_pdf"
        })

    return jsonify({
        "error": "No se pudo consultar el agente"
    }), 502


@app.get("/api/sessions")
def api_sessions():
    """Devuelve la lista de sesiones guardadas para un agente."""
    agent_key = request.args.get("agent")
    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400
    sessions = get_all_sessions(agent_key)
    return jsonify({"sessions": sessions})


@app.get("/api/history")
def api_history():
    """Devuelve el historial de mensajes de una sesión."""
    agent_key = request.args.get("agent")
    session_id = request.args.get("session_id", "")
    if agent_key not in AGENTS:
        return jsonify({"error": "Agente no válido"}), 400
    if not session_id:
        return jsonify({"error": "session_id requerido"}), 400
    messages = get_history(session_id, agent_key)
    return jsonify({"messages": messages})


if __name__ == "__main__":
    app.run(debug=True)
