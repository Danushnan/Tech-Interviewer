import { useEffect, useRef, useState } from "react";
import { Mic, Square } from "lucide-react";
import { formatTime, request } from "./learningApi";
import { Status, useOperation } from "./LearningUI";
import type { Speech } from "./learningTypes";

export type Transcript = { text: string; speech: Speech; receipt: string };
const RECORD_LIMIT = 170;

export default function VoiceInput({ onTranscript, disabled, onBusy }: {
  onTranscript: (result: Transcript | null) => void; disabled: boolean; onBusy: (busy: boolean) => void;
}) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [playback, setPlayback] = useState("");
  const { busy, error, setError, run } = useOperation();
  const media = useRef<MediaRecorder | null>(null);
  const live = useRef(false);
  const playbackUrl = useRef("");
  const timer = useRef<number | undefined>(undefined);
  const callback = useRef(onBusy);
  useEffect(() => { callback.current = onBusy; }, [onBusy]);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
      clearInterval(timer.current);
      if (media.current?.state === "recording") media.current.stop();
      media.current?.stream.getTracks().forEach(track => track.stop());
      if (playbackUrl.current) URL.revokeObjectURL(playbackUrl.current);
      callback.current(false);
    };
  }, []);

  async function capture() {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError("This browser cannot record audio here. Switch to text to continue.");
      return;
    }
    onBusy(true);
    await run("Waiting for microphone permission…", async () => {
      let stream: MediaStream | undefined;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (!live.current) {
          stream.getTracks().forEach(track => track.stop());
          return;
        }
        onTranscript(null);
        if (playbackUrl.current) URL.revokeObjectURL(playbackUrl.current);
        playbackUrl.current = "";
        setPlayback("");
        const recorder = new MediaRecorder(stream);
        const chunks: Blob[] = [];
        recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
        recorder.onstop = () => {
          clearInterval(timer.current);
          recorder.stream.getTracks().forEach(track => track.stop());
          if (!live.current) return;
          setRecording(false);
          const blob = new Blob(chunks, { type: recorder.mimeType });
          if (!blob.size) {
            onBusy(false);
            setError("The recording was empty. Record again or type your answer.");
            return;
          }
          playbackUrl.current = URL.createObjectURL(blob);
          setPlayback(playbackUrl.current);
          void run("Transcribing locally with Whisper…", async () => {
            try {
              const form = new FormData();
              form.append("file", blob, "answer." + (blob.type.includes("mp4") ? "mp4" : blob.type.includes("ogg") ? "ogg" : "webm"));
              const result = await request<Transcript>("/transcribe", "POST", form);
              if (live.current) onTranscript(result);
            } finally {
              onBusy(false);
            }
          });
        };
        recorder.onerror = () => {
          if (recorder.state === "recording") recorder.stop();
          recorder.stream.getTracks().forEach(track => track.stop());
          setError("Recording was interrupted. Record again or type your answer.");
        };
        recorder.start();
        media.current = recorder;
        setElapsed(0);
        setRecording(true);
        const start = Date.now();
        timer.current = window.setInterval(() => {
          const seconds = Math.floor((Date.now() - start) / 1000);
          setElapsed(seconds);
          if (seconds >= RECORD_LIMIT && recorder.state === "recording") recorder.stop();
        }, 250);
      } catch (cause) {
        stream?.getTracks().forEach(track => track.stop());
        onBusy(false);
        const message = cause instanceof DOMException && cause.name === "NotFoundError" ? "No microphone was found." :
          "Microphone access was denied or could not start.";
        throw new Error(message + " You can type your answer instead.");
      }
    });
  }

  return <section className="voice-input" aria-label="Voice input">
    <p>Your microphone starts when you select Record. You can review and edit the transcript before submitting.</p>
    <div className="learning-actions">
      {recording ? <button className="learn-button danger" type="button" onClick={() => media.current?.stop()}>
        <Square size={15} />Stop recording · {formatTime(elapsed)}
      </button> : <button className="learn-button secondary" type="button" disabled={disabled || !!busy} onClick={() => void capture()}>
        <Mic size={16} />{playback ? "Record again" : "Record"}
      </button>}
      {playback && <audio aria-label="Play your recording" controls src={playback} />}
    </div>
    <Status busy={busy} error={error} />
  </section>;
}
