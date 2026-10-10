"use client";

import { useState, useRef } from "react";
import { Upload, FileText, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { uploadDocument } from "@/lib/api";

interface FileUploaderProps {
  projectId: string;
  onUploadSuccess: () => void;
}

export default function FileUploader({ projectId, onUploadSuccess }: FileUploaderProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const MAX_SIZE_MB = 50;

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];

    const validExtensions = [".pdf", ".docx", ".pptx", ".txt", ".md", ".mp3", ".wav", ".m4a", ".mp4"];
    const ext = "." + file.name.split(".").pop()?.toLowerCase();
    if (!validExtensions.includes(ext)) {
      setError(`Formato de arquivo não suportado (${ext}). Envie PDF, DOCX, PPTX, TXT, MD ou Áudio/Vídeo (MP3, WAV, M4A, MP4).`);
      return;
    }

    if (file.size > MAX_SIZE_MB * 1024 * 1024) {
      setError(`O arquivo excede o limite máximo permitido de ${MAX_SIZE_MB} MB (tamanho: ${(file.size / (1024 * 1024)).toFixed(1)} MB).`);
      return;
    }

    setUploading(true);
    setError(null);
    setSuccessMsg(null);

    try {
      await uploadDocument(projectId, file);
      setSuccessMsg(`Documento "${file.name}" enviado com sucesso! Enfileirado para processamento.`);
      onUploadSuccess();
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err: any) {
      setError(err.message || "Erro ao realizar upload do documento");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="bg-surface rounded-xl border border-border p-6 shadow-sm">
      <h3 className="text-base font-semibold text-text-primary mb-2 flex items-center space-x-2">
        <FileText className="w-5 h-5 text-brand-navy-700" />
        <span>Upload de Documentos do Projeto</span>
      </h3>
      <p className="text-xs text-text-secondary mb-4">
        Formatos aceitos: PDF, DOCX, PPTX, TXT, MD e Áudio/Vídeo (MP3, WAV, M4A, MP4 via Whisper). Limite de 50 MB por arquivo.
      </p>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition flex flex-col items-center justify-center space-y-3 ${
          isDragging
            ? "border-brand-navy-700 bg-tag-bg"
            : "border-border hover:border-brand-navy-700 bg-tag-bg/30"
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.pptx,.txt,.md,.mp3,.wav,.m4a,.mp4"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        {uploading ? (
          <div className="flex flex-col items-center space-y-2">
            <Loader2 className="w-8 h-8 text-brand-navy-700 animate-spin" />
            <span className="text-sm font-medium text-text-primary">Enviando e registrando no storage...</span>
          </div>
        ) : (
          <>
            <div className="p-3 bg-surface rounded-full shadow-sm border border-border">
              <Upload className="w-6 h-6 text-text-secondary" />
            </div>
            <div>
              <p className="text-sm font-medium text-text-primary">
                Arraste um documento ou arquivo de áudio/vídeo aqui
              </p>
              <p className="text-xs text-text-secondary mt-1">PDF, DOCX, PPTX, TXT, MD, MP3, WAV, MP4</p>
            </div>
          </>
        )}
      </div>

      {error && (
        <div className="mt-4 p-3 bg-tag-bg border border-border rounded-lg flex items-center space-x-2 text-sm text-text-primary">
          <AlertCircle className="w-4 h-4 flex-shrink-0 text-brand-red" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="mt-4 p-3 bg-tag-bg border border-border rounded-lg flex items-center space-x-2 text-sm text-success">
          <CheckCircle2 className="w-4 h-4 flex-shrink-0 text-success" />
          <span>{successMsg}</span>
        </div>
      )}
    </div>
  );
}
