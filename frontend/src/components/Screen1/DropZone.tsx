import { useEffect, useRef, useState } from 'react';
import type { DragEvent } from 'react';
import { useStore } from '../../store';

export function DropZone() {
  const inputFile = useStore((s) => s.inputFile);
  const setInputFile = useStore((s) => s.setInputFile);
  const setInputType = useStore((s) => s.setInputType);
  const [over, setOver] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // Manage the object URL lifecycle so we don't leak one on every render.
  useEffect(() => {
    if (inputFile && inputFile.type.startsWith('image')) {
      const url = URL.createObjectURL(inputFile);
      setPreviewUrl(url);
      return () => URL.revokeObjectURL(url);
    }
    setPreviewUrl(null);
  }, [inputFile]);

  const handleFile = (file: File) => {
    setInputFile(file);
    if (file.type.startsWith('audio')) setInputType('audio');
    else if (/handwrit|note|sketch/i.test(file.name)) setInputType('handwriting');
    else setInputType('screenshot');
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const isAudio = inputFile?.type.startsWith('audio');

  return (
    <div
      className={`dropzone${over ? ' over' : ''}${inputFile ? ' has-file' : ''}`}
      onClick={() => fileRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
      role="button"
      tabIndex={0}
    >
      <input
        ref={fileRef}
        type="file"
        accept="image/*,audio/*"
        style={{ display: 'none' }}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFile(f);
        }}
      />
      {previewUrl ? (
        <div className="dropzone-preview">
          <img src={previewUrl} className="preview-img" alt="upload preview" />
          <span className="dropzone-filename">{inputFile?.name}</span>
        </div>
      ) : isAudio ? (
        <div className="dropzone-audiofile">
          <span className="dropzone-icon">🎙</span>
          <span className="dropzone-filename">{inputFile?.name}</span>
        </div>
      ) : (
        <>
          <div className="dropzone-icon">⤓</div>
          <div className="dropzone-text">
            <strong>Drop a screenshot, photo, or handwritten note</strong>
            or click to browse · PNG · JPG · WEBM
          </div>
        </>
      )}
    </div>
  );
}
