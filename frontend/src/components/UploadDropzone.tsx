"use client";

import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { UploadCloud, X, Film, Music } from "lucide-react";
import { clsx } from "clsx";

interface Props {
  label: string;
  accept: Record<string, string[]>;
  multiple?: boolean;
  files: File[];
  onChange: (files: File[]) => void;
}

export default function UploadDropzone({ label, accept, multiple = false, files, onChange }: Props) {
  const onDrop = useCallback(
    (accepted: File[]) => {
      onChange(multiple ? [...files, ...accepted] : accepted);
    },
    [files, multiple, onChange]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept,
    multiple,
  });

  const remove = (idx: number) => {
    onChange(files.filter((_, i) => i !== idx));
  };

  const isVideo = Object.keys(accept)[0]?.startsWith("video");

  return (
    <div className="space-y-2">
      <div
        {...getRootProps()}
        className={clsx(
          "border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors",
          isDragActive
            ? "border-brand bg-brand/10"
            : "border-surface-border hover:border-brand/50 bg-surface-card"
        )}
      >
        <input {...getInputProps()} />
        <UploadCloud className="mx-auto mb-2 text-gray-500" size={32} />
        <p className="text-sm text-gray-400">
          {isDragActive ? "Drop here…" : `${label} — drag & drop or click`}
        </p>
        <p className="text-xs text-gray-600 mt-1">
          {isVideo ? "MP4 / MOV / AVI / MKV" : "WAV / MP3 / AAC"}
        </p>
      </div>

      {files.length > 0 && (
        <ul className="space-y-1">
          {files.map((f, i) => (
            <li
              key={i}
              className="flex items-center justify-between bg-surface-card border border-surface-border rounded-lg px-3 py-2 text-sm"
            >
              <span className="flex items-center gap-2 text-gray-300">
                {isVideo ? <Film size={14} /> : <Music size={14} />}
                {f.name}
                <span className="text-gray-600 text-xs">
                  ({(f.size / 1024 / 1024).toFixed(1)} MB)
                </span>
              </span>
              <button onClick={() => remove(i)} className="text-gray-600 hover:text-red-400">
                <X size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
