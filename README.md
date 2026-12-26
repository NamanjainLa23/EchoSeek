# Tivoos Demo- Smart Seek Playback

> **AI-powered contextual video navigation** — search scenes the way you *think*, not the way you scrub.  
> A hackathon demo integrating voice search, semantic scene indexing, and LLM-driven summaries.

---

## Overview

**Smart Scene Seeker** transforms how users explore video content.  
Instead of manually scrubbing through timelines, users can **speak or type natural-language queries** like:

> “Show the scene at the morning cafe”    

The system finds relevant timestamps by combining **subtitles, scene embeddings, and FAISS-based similarity search**, then delivers **LLM-powered summaries** for quick context.

---

##cCore Features

- **Voice Search** — trigger scene lookups by natural speech.  
- **Smart Navigation** — jump to semantically relevant timestamps across the video.  
- **Contextual Recap** — resumes from your last viewed point with saved localStorage position.  
- **Silence Summaries (LLM-powered)** — uses AI to fill narrative gaps in low-dialogue segments.  
- **Fast Retrieval** — FAISS vector index built from subtitle and visual embeddings.  

---

## Architecture

tivoos-demo/
├── frontend/ # Frontend (React/Node)
│ ├── src/
│ ├── public/
│ └── package.json
├── server/ # Backend (FastAPI + FAISS)
│ ├── app.py
│ ├── embeddings/
│ ├── data/
│ └── requirements.txt
├── data/ # Subtitle + scene metadata
└── README.md

---

## Tech Stack

| Layer | Technology |
|-------|-------------|
| Frontend | React, JavaScript, Web Speech API |
| Backend | Python (FastAPI, Uvicorn) |
| Indexing | FAISS for similarity search |
| Embeddings | Bedrock |
| Utilities | FFmpeg (for segment extraction) |
| Storage | Local JSON metadata + localStorage recap state |

---


## ToDO
model change
Model	                               Size (approx)	                  RAM needed	             Fit for this job
llama3.1:8b                            ~4.9 GB                         8–12 GB                    Best first upgrade; much better JSON than 3B
mistral:7b                             ~4.1 GB                         8–12 GB                    Similar; often follows JSON well
qwen2.5:14b                            ~9 GB                           16+ GB                     Stronger grounding, fewer Dark Knight hallucinations
llama3.1:70b                           ~40 GB                          48+ GB                     Only if you have a lot of unified memory
llava:7b or llama3.2-vision:11b        ~4–7 GB                         12–16 GB                   Can actually see frames if you wire images in

For text-only descriptors on a typical MacBook: llama3.1:8b. 
For using the PNGs you already extract: a vision model, not a larger text-only Llama.

## Setup Instructions

### Clone the repo
```bash
git clone <repo-url>

brew install ollama
ollama serve &

2️⃣ Backend setup
cd tivoos-demo
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
SCENES_ENABLE=1 uvicorn server.app:app --reload --host 127.0.0.1 --port 8001

3️⃣ Frontend setup
cd ../client
npm install
npm start

4️⃣ Install FFmpeg

Smart Scene Seeker uses FFmpeg for subtitle/video segmentation.

brew install ffmpeg

update the hardcode folder name in recap.py

Usage

Open the frontend at http://localhost:3000

Select a demo video or paste a YouTube link

Use voice or text to search for a scene

The system finds best-matching timestamp and seeks instantly

Recap feature resumes your last watched moment


## Offline new video onboarding
ollama serve &
cd tivood-demo
source venv/bin/activate

###downloads srt,builds segment.json
python -m server.subtitle_pipeline_srt "videolink" --lang en --tmp-out server/captions

###
python -m server.embeddings.build_scene_descriptors --video-id <videoid> --youtube "youtube link" 
python -m server.embeddings.index_scenes --video-id <videoid>
