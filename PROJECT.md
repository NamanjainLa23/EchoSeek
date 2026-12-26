# EchoSeek: project document

As of 2026-12-26 · Naman Jain

## Contents

1. [What the project is](#1-what-the-project-is)
2. [Problem it solves](#2-problem-it-solves)
3. [Tech stack and alternatives](#3-tech-stack-and-alternatives)
4. [Code flow](#4-code-flow)
5. [System design](#5-system-design)
6. [Architectural gaps](#6-architectural-gaps)
7. [Technical interview questions](#7-technical-interview-questions)

## 1. What the project is

EchoSeek is a voice-driven video player that jumps to a scene when you describe it. It also gives a short recap of the story up to where you are.

It was built as "TiVo Guided Playback" (Smart Scene Seeker) by Team Breaking Batch, Jigyasa Luthra and Naman Jain, for Hackathon 2K25. The hackathon version ran on AWS Bedrock; the current version runs on local open models.

| Feature | State today |
| --- | --- |
| Voice search to a scene | Works for the one indexed video (`ZTqOTb-lT-k`, The Illusionist) |
| Descriptions of dialogue-free scenes from video frames | Works: 80 scenes described |
| Spoken recap | Uses the browser's speech synthesis; needs a subtitle file |
| LLM rerank of results | Optional, off unless `SMART_SEEK_LLM_RERANK=1` |
| Resume where you left off | Not active: the code is commented out, and the "Continue Watching" row is static |

## 2. Problem it solves

Viewers remember scenes, not timestamps, but players only let them navigate by time. Finding a moment means scrubbing through the timeline.

| Viewer need | Usual player | EchoSeek |
| --- | --- | --- |
| "Show me where someone is crying" | Drag the seek bar and guess | Say it, and playback jumps there |
| Find a moment with no dialogue | Subtitle search cannot find it | Searches descriptions generated from frames |
| Remember the story so far | Rewatch | A recap of up to 50 words, read aloud |

In one test, "someone is crying" now returns a shot of a woman with a tear on her cheek. Before frames were used, it returned an unrelated line about a police matter.

The hackathon pitch also made a business case: longer watch time, better retention, and scene-level metadata for later features. These are goals; the project does not measure them.

## 3. Tech stack and alternatives

Everything now runs on one laptop at no cost. AWS can be restored by swapping two import lines in `tivoos-demo/server/providers.py` and rebuilding the indexes.

| Layer | Used now | Original (AWS) | Alternatives | Why the current choice |
| --- | --- | --- | --- | --- |
| Text and vision LLM | Qwen 3.5 4B on Ollama | Claude Sonnet 4 on Bedrock | Gemma 4, Qwen 3.5 9B, hosted free tiers | Fits a 16 GB Mac and reads images |
| Embeddings | all-MiniLM-L6-v2 (384 dimensions) | Titan Text Embeddings v2 | BGE-small, nomic-embed-text, BGE-M3 | Small and fast; not benchmarked against the others |
| Vector search | FAISS flat L2 | FAISS | Chroma, Qdrant, pgvector | A few hundred vectors need no database server |
| Speech to text | Browser Web Speech API | Browser | Whisper | No setup; works only in some browsers |
| Text to speech | Browser SpeechSynthesis | Amazon Polly | Piper, Coqui | No setup |
| Backend | FastAPI, Uvicorn | Same | Flask, Express | Typed request models and simple routing |
| Frontend | React 19, react-player, Tailwind, Framer Motion | Same | Next.js | A single-page demo needs no server rendering |
| Video and subtitles | yt-dlp, ffmpeg, pysrt | Same | Whisper for videos without subtitles | Standard tools |

## 4. Code flow

An offline pipeline prepares each video once, and two request paths use the result. Commands run from `tivoos-demo/`.

### Offline indexing

1. `server/subtitle_pipeline_srt.py` downloads subtitles with yt-dlp and merges cues into windows (gap up to 0.6 s, at most 25 s or 600 characters when merging). Output: `segments.json`.
2. `server/embeddings/index_store.py` embeds each window. Output: `faiss.index` and `meta.json`.
3. `server/embeddings/build_scene_descriptors.py` finds subtitle gaps of 6 s or more, splits ranges over 45 s, extracts up to 3 frames with ffmpeg and asks the vision model for JSON. Output: `scenes.jsonl`.
4. `server/embeddings/index_scenes.py` embeds those descriptions. Output: `faiss_scenes.index` and `scenes_meta.json`.

### Voice search

1. `useSpeech` in `frontend/src/App.js` captures speech and posts `{transcript, video_id}` to `/api/process_voice`.
2. `server/routers/generate.py` calls `search_timestamps` with `k=1`.
3. `server/embeddings/runtime.py` embeds the query and takes the 5 nearest subtitle windows.
4. With `SCENES_ENABLE=1`, it also takes the 5 nearest scene descriptions, merges both by distance and drops hits within 2 s of each other.
5. With `SMART_SEEK_LLM_RERANK=1`, the LLM picks one of the top 5.
6. The API returns a timestamp, and the player seeks to it. A subtitle hit seeks to the window start; a scene hit seeks to the middle of the range.

### Recap

1. The Recap button posts `{video_id, timestamp}` to `/api/recap`.
2. `server/routers/recap.py` reads the `.srt` file and keeps lines that end before the timestamp, limited to the last 3,000 characters.
3. The LLM writes a recap, which is cut to 50 words.
4. The browser reads it aloud and shows the words on screen.

## 5. System design

The system is a single-machine design: heavy work happens offline, so a search only embeds one query and scans a few hundred vectors.

```mermaid
flowchart LR
    YT[YouTube]
    UI["Browser (React)<br/>speech recognition, player,<br/>speech synthesis"]
    API["FastAPI backend<br/>/api/process_voice, /api/recap<br/>embedding model in process"]
    LLM["Ollama<br/>Qwen 3.5 4B"]
    DISK[("Files on disk<br/>FAISS indexes, JSON metadata,<br/>subtitle files")]
    PIPE["Offline pipeline<br/>merge subtitles, embed,<br/>extract frames, describe scenes"]

    YT -. video stream .-> UI
    UI <-- HTTP --> API
    API <-- "rerank, recap" --> LLM
    DISK -- read --> API
    YT -- "video, subtitles" --> PIPE
    PIPE -- writes --> DISK
    PIPE <-- vision --> LLM
```

| Decision | Effect |
| --- | --- |
| Index videos offline | Fast search; a new video needs a manual pipeline run |
| Separate indexes for subtitles and scenes | Each can be rebuilt alone; results are merged by distance |
| Exact (flat) vector search | No tuning and exact results; cost grows linearly with vectors |
| Files in place of a database | Nothing to run; no concurrent updates or metadata queries |
| One provider file | Local and AWS backends share the same method names |
| LLM rerank optional | Keeps the default search path free of LLM latency |

To serve many users and videos, it would need a shared vector database, a job queue for indexing, object storage for media, and a model server that batches requests.

## 6. Architectural gaps

The biggest gaps are in search quality: nothing rejects a bad match, and nothing measures whether results are right.

### Search quality

| Gap | Effect | Fix |
| --- | --- | --- |
| No evaluation set | Model changes cannot be compared | Label 30 to 50 queries with correct timestamps; track hit rate |
| No score threshold | A query with no matching scene still seeks somewhere | Return "not found" above a distance cutoff |
| 79 of 80 scene titles are the movie name | Adds the same words to almost every scene embedding | Ask for a scene-specific title, or leave the title out of the embedded text |
| `[Music]` cues count as dialogue | Some silent stretches are never described; one window spans 185 s | Drop non-speech tags before detecting gaps |
| Subtitle and scene distances are ranked together | One text style can crowd out the other | Rank each list, then fuse by rank |
| Vector search only | Names and exact quotes can be missed | Add keyword search (BM25) |

### Product and code

| Gap | Effect | Fix |
| --- | --- | --- |
| One indexed video, IDs hardcoded in the frontend | Other tiles return an error on voice search | Serve the video list from the backend |
| Recap ignores frames and earlier story beyond 3,000 characters | Partial recaps | Summarize in chunks and include scene descriptions |
| Recap is cut at 50 words | Can stop mid-sentence, losing the cliffhanger | Ask for the length in the prompt and trim at a sentence |
| Resume is not implemented | A pitched feature is missing | Save and restore the position |
| Timestamp 0 is ignored by the frontend; no hit makes the API fail | Silent failure or a 500 error | Check for null, and allow an empty result |
| No endpoint clears caches, and scene caches are never cleared | Restart needed after re-indexing | Add a reload endpoint |

### Operations

| Gap | Effect | Fix |
| --- | --- | --- |
| `/api/generate` is open to any caller | Anyone who can reach the server can use the model | Remove it or add authentication and rate limits |
| `server/routers/` is not committed to git | A fresh clone does not run | Commit the folder |
| README skips the `index_store` step | New video setup fails | Add the step |
| No automated backend tests | Regressions reach the demo | Test retrieval and the API |
| Switching backends needs a full re-index | Vector sizes differ | Store indexes per embedding model |

## 7. Technical interview questions

Short answers to rehearse; expand each with an example from the demo.

### Retrieval and embeddings

**What is an embedding, and why use it here?**
A vector that places similar meanings close together. It lets "someone is crying" match a description mentioning a tear.

**Why FAISS with a flat L2 index?**
A few hundred vectors make exact search cheap. At millions, use an approximate index such as HNSW or IVF, trading some recall for speed.

**L2 or cosine similarity?**
MiniLM outputs unit-length vectors, so both give the same ranking: squared L2 distance equals 2 − 2 × cosine.

**What happens if you change the embedding model?**
Every index must be rebuilt. Vectors from different models are not comparable, even at the same size.

**How do you chunk subtitles, and why?**
Adjacent cues are merged into windows. Single lines carry too little context; very long windows blur meaning and give imprecise seek points.

### LLMs and prompting

**Is this RAG?**
It is retrieval first, with optional LLM selection. The recap is not retrieval-based: it passes the recent transcript to the model.

**Why rerank, and what does it cost?**
The LLM can reason about intent across candidates. It adds seconds of latency and can pick wrongly, so it is off by default.

**How do you get reliable JSON from a small model?**
Use Ollama's JSON format mode, set temperature to 0, parse defensively, and keep a fallback.

**How do you handle hallucinated descriptions?**
Prompt for visible facts only and store a confidence value. Today nothing filters on it, which is a gap.

**Local model or hosted API?**
Local is free and keeps data on the machine. Hosted models are usually more accurate and scale without your hardware.

### Design and engineering

**How did you move from AWS to open models?**
Adapter classes copy the Bedrock response shape, and one provider file selects the backend. Embedding indexes are rebuilt after a switch.

**How would you scale to 10,000 videos?**
Queue indexing jobs, store media in object storage, use a vector database filtered by video, cache frequent queries, and run a batched model server.

**How would you measure success?**
Offline: hit rate at 1 and 5, and mean reciprocal rank, on labelled queries. Online: successful seeks, repeated queries and latency.

**What was the hardest bug?**
Scene results never appeared: they were appended after 5 subtitle hits and cut off. Voice search also requested 1 result, so rerank had nothing to choose from.

**What would you improve first?**
Build the evaluation set, then add a "not found" threshold and fix scene titles. Without measurement, other changes are guesses.

**What was your contribution?**
Prepare your own answer, separating your work from your teammate's.
