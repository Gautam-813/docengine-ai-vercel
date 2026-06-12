'use client';

import { useState, useCallback, useRef } from 'react';
import { useEditor } from '@/contexts/EditorContext';
import { api } from '@/services/api';

interface SignaturePlacementProps {
  documentId: string;
}

export function SignaturePlacement({ documentId }: SignaturePlacementProps) {
  const { activeTool, setActiveTool, addShape, pageNumber, strokeColor } = useEditor();
  const [signatures, setSignatures] = useState<Array<{ id: string; url: string }>>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [signatureMode, setSignatureMode] = useState<'draw' | 'type' | 'upload'>('draw');
  const [typedName, setTypedName] = useState('');
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [isDrawing, setIsDrawing] = useState(false);
  const [lastPos, setLastPos] = useState<{ x: number; y: number } | null>(null);

  // Load signatures on mount
  const loadSignatures = useCallback(async () => {
    try {
      const sigs = await api.listSignatures();
      setSignatures(sigs);
    } catch (err) {
      console.warn('Could not load signatures:', err);
    }
  }, []);

  // Start drawing
  const handleMouseDown = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    setIsDrawing(true);
    setLastPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
  }, []);

  // Continue drawing
  const handleMouseMove = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing || !canvasRef.current || !lastPos) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    ctx.beginPath();
    ctx.moveTo(lastPos.x, lastPos.y);
    ctx.lineTo(x, y);
    ctx.strokeStyle = '#000000';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.stroke();

    setLastPos({ x, y });
  }, [isDrawing, lastPos]);

  // Stop drawing
  const handleMouseUp = useCallback(() => {
    setIsDrawing(false);
    setLastPos(null);
  }, []);

  // Save signature
  const handleSaveSignature = useCallback(async () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    canvas.toBlob(async (blob) => {
      if (!blob) return;

      const formData = new FormData();
      formData.append('file', blob, 'signature.png');

      try {
        const result = await api.saveSignature(formData);
        setSignatures((prev) => [...prev, { id: result.id, url: result.url }]);
        setShowCreate(false);
      } catch (err) {
        console.error('Failed to save signature:', err);
      }
    }, 'image/png');
  }, []);

  // Place signature on PDF
  const handlePlaceSignature = useCallback((sig: { id: string; url: string }) => {
    addShape({
      id: `sig_${Date.now()}`,
      type: 'signature',
      pageNumber,
      data: {
        signatureId: sig.id,
        signatureUrl: sig.url,
        x: 100,
        y: 100,
        width: 150,
        height: 50,
      },
      createdAt: Date.now(),
    });
    setActiveTool('select');
  }, [addShape, pageNumber, setActiveTool]);

  if (activeTool !== 'signature') return null;

  return (
    <div className="absolute top-20 left-1/2 -translate-x-1/2 bg-white rounded-xl shadow-lg border border-slate-200 p-4 z-50 w-80">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-slate-900">Place Signature</h3>
        <button
          onClick={() => setActiveTool('select')}
          className="p-1 text-slate-400 hover:text-slate-600"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {!showCreate ? (
        <>
          {/* Saved signatures */}
          {signatures.length > 0 && (
            <div className="mb-3">
              <p className="text-xs text-slate-500 mb-2">Your signatures</p>
              <div className="grid grid-cols-2 gap-2">
                {signatures.map((sig) => (
                  <button
                    key={sig.id}
                    onClick={() => handlePlaceSignature(sig)}
                    className="border border-slate-200 rounded-lg p-2 hover:border-primary-300 hover:bg-primary-50 transition-colors"
                  >
                    <img src={sig.url} alt="Signature" className="w-full h-12 object-contain" />
                  </button>
                ))}
              </div>
            </div>
          )}

          <button
            onClick={() => { setShowCreate(true); loadSignatures(); }}
            className="w-full py-2 text-sm font-medium text-primary-600 bg-primary-50 rounded-lg hover:bg-primary-100 transition-colors"
          >
            Create New Signature
          </button>
        </>
      ) : (
        <>
          {/* Signature creation */}
          <div className="flex gap-2 mb-3">
            {(['draw', 'type', 'upload'] as const).map((mode) => (
              <button
                key={mode}
                onClick={() => setSignatureMode(mode)}
                className={`flex-1 py-1.5 text-xs font-medium rounded-lg transition-colors ${
                  signatureMode === mode
                    ? 'bg-primary-100 text-primary-700'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {mode.charAt(0).toUpperCase() + mode.slice(1)}
              </button>
            ))}
          </div>

          {signatureMode === 'draw' && (
            <div className="border border-slate-200 rounded-lg overflow-hidden mb-3">
              <canvas
                ref={canvasRef}
                width={280}
                height={100}
                className="w-full bg-white cursor-crosshair"
                onMouseDown={handleMouseDown}
                onMouseMove={handleMouseMove}
                onMouseUp={handleMouseUp}
                onMouseLeave={handleMouseUp}
              />
              <div className="px-3 py-1.5 bg-slate-50 text-xs text-slate-400 text-center">
                Draw your signature above
              </div>
            </div>
          )}

          {signatureMode === 'type' && (
            <div className="mb-3">
              <input
                type="text"
                value={typedName}
                onChange={(e) => setTypedName(e.target.value)}
                placeholder="Type your name"
                className="w-full px-3 py-2 text-lg border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500 font-serif italic"
              />
            </div>
          )}

          {signatureMode === 'upload' && (
            <div className="border-2 border-dashed border-slate-200 rounded-lg p-6 text-center mb-3">
              <p className="text-sm text-slate-500">Drop signature image or click to upload</p>
              <input type="file" accept="image/*" className="mt-2" />
            </div>
          )}

          <div className="flex gap-2">
            <button
              onClick={() => setShowCreate(false)}
              className="flex-1 py-2 text-sm font-medium text-slate-600 bg-slate-100 rounded-lg hover:bg-slate-200"
            >
              Back
            </button>
            <button
              onClick={handleSaveSignature}
              className="flex-1 py-2 text-sm font-medium text-white bg-primary-600 rounded-lg hover:bg-primary-700"
            >
              Save & Place
            </button>
          </div>
        </>
      )}
    </div>
  );
}
