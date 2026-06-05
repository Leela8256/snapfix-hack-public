import { useEffect, useRef, useState } from 'react';
import { useStore } from '../../store';

export function AudioRecorder() {
  const setInputFile = useStore((s) => s.setInputFile);
  const setInputType = useStore((s) => s.setInputType);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | undefined>(undefined);

  useEffect(() => () => clearInterval(timerRef.current), []);

  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks: BlobPart[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = () => {
        const blob = new Blob(chunks, { type: 'audio/webm' });
        const file = new File([blob], 'voice-report.webm', { type: 'audio/webm' });
        setInputFile(file);
        setInputType('audio');
        stream.getTracks().forEach((t) => t.stop());
      };
      recorder.start();
      mediaRef.current = recorder;
      setRecording(true);
      setSeconds(0);
      timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      /* mic permission denied — silently ignore */
    }
  };

  const stop = () => {
    mediaRef.current?.stop();
    clearInterval(timerRef.current);
    setRecording(false);
  };

  return (
    <div className="audio-recorder">
      {recording ? (
        <button onClick={stop} className="btn btn-stop">
          <span className="rec-dot" /> Stop · {seconds}s
        </button>
      ) : (
        <button onClick={start} className="btn btn-record">
          ◉ Record a voice description
        </button>
      )}
    </div>
  );
}
