import json
import re
from functools import lru_cache
from hmac import compare_digest, digest
from itertools import chain
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import HTTPException

from .config import get_settings
from .learning_models import Speech

AUDIO_TYPES = {
    'audio/webm': '.webm',
    'video/webm': '.webm',
    'audio/mp4': '.mp4',
    'audio/ogg': '.ogg',
    'audio/wav': '.wav',
    'audio/x-wav': '.wav',
    'audio/mpeg': '.mp3',
}
SAMPLE_RATE = 16_000
MAX_SECONDS = 180


def receipt(workspace_key, data):
    return digest(workspace_key.encode(), json.dumps(data, sort_keys=True).encode(), 'sha256').hex()


def valid_receipt(workspace_key, speech, signature):
    return bool(signature) and compare_digest(receipt(workspace_key, speech), signature)


def speech_metrics(text, duration, segments):
    words = len(re.findall(r"\b[\w’'-]+\b", text))
    fillers = len(re.findall(r'\b(um|uh|erm|hmm)\b', text, re.I))
    duration = round(max(0, duration), 2)
    return Speech(
        duration_seconds=duration,
        word_count=words,
        words_per_minute=min(3000.0, round(words * 60 / max(duration, 1), 1)),
        filler_count=fillers,
        fillers_per_minute=min(3000.0, round(fillers * 60 / max(duration, 1), 1)),
        pauses=[
            {'start': round(a.end, 2), 'end': round(b.start, 2)}
            for a, b in zip(segments, segments[1:])
            if 0 <= a.end < b.start <= duration and b.start - a.end > 2
        ][:90],
    )


@lru_cache(maxsize=2)
def load_whisper(model_name):
    from faster_whisper import WhisperModel

    return WhisperModel(model_name, device='cpu', compute_type='int8')


def decode_recording(path):
    import av
    import numpy as np

    chunks = []
    sample_count = 0
    with av.open(str(path), mode='r') as container:
        resampler = av.AudioResampler(format='s16', layout='mono', rate=SAMPLE_RATE)
        for frame in chain(container.decode(audio=0), (None,)):
            if frame is not None:
                frame.pts = None
            for block in resampler.resample(frame):
                samples = block.to_ndarray().reshape(-1)
                sample_count += samples.size
                if sample_count > MAX_SECONDS * SAMPLE_RATE:
                    raise HTTPException(422, 'Record for at most three minutes, or type your answer.')
                chunks.append(samples)
    if not sample_count:
        raise HTTPException(422, 'The recording did not contain any audio.')
    return np.concatenate(chunks).astype(np.float32) / 32768


def transcribe_file(file, workspace_key):
    settings = get_settings()
    if not settings.enable_whisper:
        raise HTTPException(503, 'Local Whisper is disabled. You can type your answer.')
    extension = AUDIO_TYPES.get((file.content_type or '').split(';')[0].strip().lower())
    if not extension:
        raise HTTPException(415, 'This recording format is unsupported. You can type your answer.')
    content = file.file.read(15 * 1024 * 1024 + 1)
    if not content:
        raise HTTPException(422, 'The recording was empty. Try recording again.')
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(413, 'Keep recordings under 15 MB.')
    with NamedTemporaryFile(suffix=extension, delete=False) as temporary:
        temporary.write(content)
        path = Path(temporary.name)
    try:
        # Bound decoding independently of container duration metadata and Whisper.
        samples = decode_recording(path)
        model = load_whisper(settings.whisper_model)
        segments, info = model.transcribe(samples, word_timestamps=True)
        segments = list(segments)
        text = ' '.join(segment.text.strip() for segment in segments).strip()
        if not text:
            raise HTTPException(422, 'No speech was recognised. Record again or type your answer.')
        stats = speech_metrics(text, min(info.duration, MAX_SECONDS), segments).model_dump()
        return {
            **stats,
            'text': text[:6000],
            'speech': stats,
            'receipt': receipt(workspace_key, stats),
            'note': 'Approximate speech observations can miss fillers or pauses. Edit the transcript before submitting.',
        }
    except ImportError as exc:
        raise HTTPException(503, 'Install faster-whisper on the server or type your answer.') from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            422, 'Local transcription could not read this recording. Try again or type your answer.'
        ) from exc
    finally:
        path.unlink(missing_ok=True)
