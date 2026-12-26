import os
from pathlib import Path
import base64
import httpx
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv(Path(__file__).resolve().parent / ".env")

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
EMBED_MODEL_NAME = os.getenv("EMBED_MODEL_NAME", "all-MiniLM-L6-v2")


def _configure_hf_auth() -> None:
    token = (os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN") or "").strip()
    if not token:
        return
    os.environ["HF_TOKEN"] = token
    os.environ["HUGGING_FACE_HUB_TOKEN"] = token
    try:
        from huggingface_hub import login
        login(token=token, add_to_git_credential=False)
    except Exception:
        pass


_configure_hf_auth()

class OllamaLLM:
    """Local chat/vision model via Ollama."""
    def __init__(self):
        self.client = httpx.Client(timeout=300.0)
        self.model_id = OLLAMA_MODEL

    def create_bedrock_client(self):
        pass

    def call_model(self, prompt=None, sys_prompt=None, role="user", images=None, json_mode=False):
        if not prompt:
            raise ValueError("Prompt cannot be empty")
        messages = []
        if sys_prompt:
            messages.append({"role": "system", "content": sys_prompt})
        msg = {"role": role, "content": prompt}
        if images:
            msg["images"] = [base64.b64encode(Path(p).read_bytes()).decode("ascii") for p in images]
        messages.append(msg)

        payload = {
            "model": self.model_id,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_predict": 2000, "num_ctx": 8192},
        }
        if json_mode:
            payload["format"] = "json"

        resp = self.client.post(f"{OLLAMA_HOST}/api/chat", json=payload)
        resp.raise_for_status()
        text = resp.json().get("message", {}).get("content", "")
        return {"content": [{"type": "text", "text": text}]}


class LocalEmbedder:
    """
    Local embedder via SentenceTransformer, drop in replacement for TitanModel embeddings.
    """
    _model = None
    def __init__(self):
        if LocalEmbedder._model is None:
            token = (os.getenv("HF_TOKEN") or "").strip() or None
            try:
                LocalEmbedder._model = SentenceTransformer(
                    EMBED_MODEL_NAME, token=token, local_files_only=True
                )
            except Exception:
                LocalEmbedder._model = SentenceTransformer(EMBED_MODEL_NAME, token=token)
        self.model = LocalEmbedder._model

    def create_bedrock_client(self):
        pass

    # def call_module(self, text, role="user"):
    #     vec = self.mode.encode(text, normalize_embeddings=False)
    #     return {"embeddings": vec.tolist()}

    def embed_batch(self, texts):
        return self.model.encode(texts, normalize_embeddings=False).tolist()