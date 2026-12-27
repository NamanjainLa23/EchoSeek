from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, List, Optional
from server.embeddings.runtime import search_timestamps 
from server.providers import LLM

router = APIRouter(prefix="/api", tags=["bedrock"])

# Create a single process-wide model instance
_model = LLM()

#input 
class VoiceInputRequest(BaseModel):
    transcript: str
    video_id: str

class VoiceResponse(BaseModel):
    response: str
    raw: Dict[str, Any]

def _ensure_client():
    # Make sure the bedrock client exists before we invoke
    if _model.client is None:
        _model.create_bedrock_client()
        if _model.client is None:
            raise RuntimeError("Failed to initialize Bedrock client")

def _extract_text(result: Dict[str, Any]) -> str:
    content = result.get("content", [])
    if isinstance(content, list):
        parts: List[str] = []
        for blk in content:
            if isinstance(blk, dict) and blk.get("type") == "text":
                parts.append(blk.get("text", ""))
        return "".join(parts)
    return ""

class GenerateRequest(BaseModel):
    prompt: Optional[str] = None      # your class currently overrides this internally for testing
    sys_prompt: Optional[str] = None
    role: str = "user"

class GenerateResponse(BaseModel):
    output: str
    raw: Dict[str, Any]

class SeekCandidate(BaseModel):
    timestamp: int
    score: float
    text: str

class SeekRequest(BaseModel):
    video_id: str
    query: Optional[str] = None    # if provided, we run embeddings search
    k: int = 1 

#return timestamp
class SeekResponse(BaseModel):
    status: str
    message: str
    video_id: str
    timestamp: int

@router.get("/healthz")
def healthz():
    return {"ok": True}

@router.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest):
    try:
        _ensure_client()
        # NOTE: Your current AnthropicModel.call_model ignores the incoming prompt
        # and overrides it with "Say hello in 3 languages!" for testing.
        # We still pass through the fields so when you remove that override,
        # this endpoint will start using the real request data.
        result = _model.call_model(
            prompt=req.prompt,
            sys_prompt=req.sys_prompt,
            role=req.role,
        )
        text = _extract_text(result)
        return GenerateResponse(output=text or "", raw=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/process_voice", response_model=SeekResponse)
def process_voice(req: VoiceInputRequest):
    # Extract data directly from the request (FastAPI automatically parses JSON)
    video_id = req.video_id
    query = req.transcript

    if not isinstance(video_id, str) or not video_id.strip():
        raise HTTPException(status_code=422, detail="Missing or invalid 'video_id' in payload.")
    if not isinstance(query, str) or not query.strip():
        raise HTTPException(status_code=422, detail="Missing or invalid 'transcript' in payload.")

    # 2) Build seek request and call seek_video directly
    seek_req = SeekRequest(video_id=video_id, query=query, k=1)
    
    # 3) Call seek_video function directly instead of making HTTP request
    try:
        return seek_video(seek_req)
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        # Convert other exceptions to 500 errors
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

@router.post("/seek_video", response_model=SeekResponse)
def seek_video(req: SeekRequest):
    try:
        suggested_ts: Optional[int] = None
        candidates_payload: Optional[List[SeekCandidate]] = None
        used_embeddings = False

        if req.query:
            hits = search_timestamps(video_id=req.video_id, query=req.query, k=req.k)
            if hits:
                suggested_ts = int(hits[0]["timestamp"])
                candidates_payload = [
                    SeekCandidate(timestamp=int(h["timestamp"]), score=float(h["score"]), text=h.get("text", ""))
                    for h in hits
                ]
                used_embeddings = True

        msg = "Embeddings suggestion returned" if suggested_ts is not None else "No suggestion found"
        return SeekResponse(
            status="success",
            message=msg,
            video_id=req.video_id,
            timestamp=suggested_ts
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))