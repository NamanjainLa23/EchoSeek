from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict
from pathlib import Path 
# import boto3
import os
from datetime import datetime
import pysrt
from server.providers import LLM

router = APIRouter(prefix="/api", tags=["recap"])

_model = LLM()

ROOT = Path(__file__).resolve().parents[2]

def _ensure_client():
    if _model.client is None:
        _model.create_bedrock_client()
        if _model.client is None:
            raise RuntimeError("Failed to initialize Bedrock client")

# ---------- Request / Response Schemas ----------

class RecapRequest(BaseModel):
    video_id: str
    timestamp: int  # seconds watched

class RecapResponse(BaseModel):
    summary: str
    # audio_url: str


# ---------- Core Functions ----------

def find_srt(video_id: str) -> str:
    candidates = [
        ROOT / "server" / "captions" / f"{video_id}.en.srt",
        ROOT / f"{video_id}.en.srt"
    ]
    for p in candidates:
        if p.exists():
            return p
    raise HTTPException(status_code=404, detail=f"SRT file not found: {video_id}")

def summarize_transcript(video_id: str, timestamp: int) -> str:
    """
    Parse the .srt file for the given video ID and extract transcript up to the given timestamp (in seconds).
    Use the extracted transcript to generate a summary.
    """
    # srt_path = f"/Users/namanjain/EchoSeek/tivoos-demo/D2krcvO3z1A.en.srt"
    # if not os.path.exists(srt_path):
    #     raise HTTPException(status_code=404, detail=f"SRT file not found: {srt_path}")

    srt_path = find_srt(video_id)

    subs = pysrt.open(srt_path, encoding='utf-8-sig')
    lines = []
    for sub in subs:
        end_time = sub.end.hours * 3600 + sub.end.minutes * 60 + sub.end.seconds
        if end_time <= timestamp:
            lines.append(sub.text.strip().replace("\n", " "))

    if not lines:
        raise HTTPException(status_code=400, detail="No transcript found for this timestamp")

    full_transcript = " ".join(lines)

    if len(full_transcript) > 3000:
        full_transcript = full_transcript[-3000:]

    prompt = (
        f"Provide a concise, engaging spoken recap of what happened so far in the video. "
        f"Focus on key story events, and end with a natural cliffhanger.\n\n"
        f"Transcript: {full_transcript}"
    )

    _ensure_client()
    result = _model.call_model(prompt=prompt, role="user")
    text_blocks = result.get("content", [])
    summary = ""
    for blk in text_blocks:
        if isinstance(blk, dict) and blk.get("type") == "text":
            summary += blk.get("text", "") + " "

    # Limit summary to ~50 words for 20s max audio
    words = summary.strip().split()
    limited_summary = " ".join(words[:50])  # adjust to 45–60 as needed
    return limited_summary


# def text_to_speech(summary: str, output_filename: str) -> str:
#     """
#     Convert summary text to speech using AWS Polly and return the S3 or local file URL.
#     """
#     polly = boto3.client("polly", region_name="us-east-1")

#     response = polly.synthesize_speech(
#         Text=summary,
#         OutputFormat="mp3",
#         VoiceId="Joanna"
#     )

#     audio_dir = "server/static/audio"
#     os.makedirs(audio_dir, exist_ok=True)
#     file_path = os.path.join(audio_dir, output_filename)

#     with open(file_path, "wb") as f:
#         f.write(response["AudioStream"].read())

#     # Return relative URL so frontend can play it
#     public_base = os.getenv("PUBLIC_BASE_URL", "http://localhost:8001").rstrip("/")
#     return f"{public_base}/static/audio/{output_filename}"


# ---------- Endpoint ----------

@router.post("/recap", response_model=RecapResponse)
def generate_recap(req: RecapRequest):
    """
    Generate a recap summary from transcript
    Convert it to audio using Polly/ Browser TTS (if available)
    Return summary + audio URL
    """
    #for Amazon Polly
    # try:
    #     summary = summarize_transcript(req.video_id, req.timestamp)

    #     if not summary:
    #         raise HTTPException(status_code=500, detail="Failed to generate summary.")

    #     filename = f"{req.video_id}_{req.timestamp}_{datetime.now().timestamp():.0f}.mp3"
    #     audio_url = text_to_speech(summary, filename)

    #     return RecapResponse(summary=summary, audio_url=audio_url)

    # except Exception as e:
    #     raise HTTPException(status_code=500, detail=str(e))


    #for fallback to browser TTS
    try:
        summary = summarize_transcript(req.video_id, req.timestamp)
        if not summary:
            raise HTTPException(status_code=500, detail="Failed to generate summary.")

        return RecapResponse(summary=summary)

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))