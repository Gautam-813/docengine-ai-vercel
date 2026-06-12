'use client';

import { useState, useRef, useCallback, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Card, Button } from '@/components/ui';
import { api } from '@/services/api';

// ── Types ──────────────────────────────────────────────────────────────────

interface Watermark {
  id: number;
  type: string;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
  transparency: number;
  background_complexity: string;
  confidence: number;
}

type Step = 'upload' | 'detect' | 'result';

const WATERTYPE_LABELS: Record<string, { label: string; color: string; icon: string }> = {
  text: { label: 'Text Watermark', color: 'border-blue-400 bg-blue-50', icon: 'Aa' },
  logo: { label: 'Logo', color: 'border-purple-400 bg-purple-50', icon: '◆' },
  stamp: { label: 'Stamp', color: 'border-red-400 bg-red-50', icon: '◎' },
  semi_transparent: { label: 'Semi-transparent', color: 'border-amber-400 bg-amber-50', icon: '◐' },
  pattern: { label: 'Pattern', color: 'border-green-400 bg-green-50', icon: '▦' },
  full_overlay: { label: 'Full Overlay', color: 'border-slate-400 bg-slate-50', icon: '⊞' },
};

// ── Step Indicator ─────────────────────────────────────────────────────────

function StepIndicator({ current, steps }: { current: Step; steps: { id: Step; label: string }[] }) {
  const idx = steps.findIndex((s) => s.id === current);
  return (
    <div className="flex items-center gap-2 mb-6 flex-wrap">
      {steps.map((s, i) => (
        <div key={s.id} className="flex items-center gap-2">
          <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-colors ${
            i <= idx ? 'bg-primary-600 text-white' : 'bg-slate-200 text-slate-400'
          }`}>{i + 1}</div>
          <span className={`text-sm font-medium ${i <= idx ? 'text-primary-700' : 'text-slate-400'}`}>{s.label}</span>
          {i < steps.length - 1 && <div className={`w-8 h-0.5 hidden sm:block ${i < idx ? 'bg-primary-400' : 'bg-slate-200'}`} />}
        </div>
      ))}
    </div>
  );
}

// ── Watermark Card ─────────────────────────────────────────────────────────

function WatermarkCard({ wm, selected, onToggle }: { wm: Watermark; selected: boolean; onToggle: () => void }) {
  const info = WATERTYPE_LABELS[wm.type] || { label: 'Unknown', color: 'border-slate-400 bg-slate-50', icon: '?' };
  const confidencePct = Math.round(wm.confidence * 100);

  return (
    <div
      className={`border rounded-xl p-4 cursor-pointer transition-all ${
        selected ? 'border-primary-400 bg-primary-50/50 shadow-sm ring-2 ring-primary-200' : 'border-slate-200 hover:border-slate-300 bg-white'
      }`}
      onClick={onToggle}
    >
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className={`w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold ${
            info.color.split(' ')[1]
          }`}>{info.icon}</span>
          <div>
            <span className="text-sm font-semibold text-slate-900">{info.label}</span>
            {wm.label && <span className="text-xs text-slate-500 ml-1">— {wm.label}</span>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className={`text-xs font-medium px-1.5 py-0.5 rounded ${
            confidencePct > 80 ? 'bg-green-50 text-green-700' :
            confidencePct > 50 ? 'bg-amber-50 text-amber-700' :
            'bg-red-50 text-red-700'
          }`}>{confidencePct}%</span>
          <input
            type="checkbox"
            checked={selected}
            onChange={onToggle}
            className="rounded text-primary-600 focus:ring-primary-500 w-4 h-4"
          />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-xs text-slate-500">
        <span>Position: ({wm.x}, {wm.y})</span>
        <span>Size: {wm.width}×{wm.height}px</span>
        <span>Transparency: {Math.round((1 - wm.transparency) * 100)}%</span>
        <span className="capitalize">Background: {wm.background_complexity}</span>
      </div>
    </div>
  );
}

// ── Main Page ──────────────────────────────────────────────────────────────

export default function WatermarkRemovalPage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);

  // State
  const [step, setStep] = useState<Step>('upload');
  const [originalFile, setOriginalFile] = useState<File | null>(null);
  const [originalUrl, setOriginalUrl] = useState<string>('');
  const [imageDimensions, setImageDimensions] = useState({ width: 0, height: 0 });
  const [watermarks, setWatermarks] = useState<Watermark[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [resultUrl, setResultUrl] = useState<string>('');
  const [resultMessage, setResultMessage] = useState('');

  // UI state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<string | null>(null);
  const [method, setMethod] = useState('auto');

  // Cleanup blob URLs
  useEffect(() => {
    return () => {
      if (originalUrl && originalUrl.startsWith('blob:')) URL.revokeObjectURL(originalUrl);
    };
  }, [originalUrl]);

  const reset = useCallback(() => {
    setStep('upload');
    setOriginalFile(null);
    if (originalUrl && originalUrl.startsWith('blob:')) URL.revokeObjectURL(originalUrl);
    setOriginalUrl('');
    setWatermarks([]);
    setSelectedIds(new Set());
    setResultUrl('');
    setResultMessage('');
    setError(null);
    setUploadProgress(null);
  }, [originalUrl]);

  const toggleWatermark = useCallback((id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const selectAll = useCallback(() => {
    setSelectedIds(new Set(watermarks.map((w) => w.id)));
  }, [watermarks]);

  const deselectAll = useCallback(() => {
    setSelectedIds(new Set());
  }, []);

  const handleFileSelect = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const validTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/tiff', 'image/gif'];
    if (!validTypes.includes(file.type)) {
      setError('Unsupported file type. Please upload JPEG, PNG, WebP, TIFF, or GIF.');
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      setError('File too large. Maximum size is 20MB.');
      return;
    }

    setLoading(true);
    setError(null);
    setUploadProgress(`Analyzing ${file.name} for watermarks...`);

    if (originalUrl && originalUrl.startsWith('blob:')) URL.revokeObjectURL(originalUrl);
    const url = URL.createObjectURL(file);
    setOriginalUrl(url);
    setOriginalFile(file);

    const img = new Image();
    img.onload = () => setImageDimensions({ width: img.width, height: img.height });
    img.src = url;

    try {
      const result = await api.detectWatermarks(file);
      if (result.has_watermarks && result.watermarks.length > 0) {
        setWatermarks(result.watermarks);
        setSelectedIds(new Set(result.watermarks.map((w) => w.id)));
        setUploadProgress(`✅ Found ${result.total_watermarks} watermark(s)`);
      } else {
        setWatermarks([]);
        setSelectedIds(new Set());
        setUploadProgress('✅ No watermarks detected. You can still manually select regions to clean.');
      }
      setStep('detect');
    } catch (err) {
      setError((err as { message?: string })?.message || 'Detection failed');
      setUploadProgress('❌ Detection failed');
    } finally {
      setLoading(false);
      setTimeout(() => setUploadProgress(null), 4000);
    }
  }, [originalUrl]);

  const handleDetectAgain = useCallback(async () => {
    if (!originalFile) return;
    setLoading(true);
    setError(null);
    try {
      const result = await api.detectWatermarks(originalFile);
      if (result.has_watermarks && result.watermarks.length > 0) {
        setWatermarks(result.watermarks);
        setSelectedIds(new Set(result.watermarks.map((w) => w.id)));
        setUploadProgress(`✅ Re-detected ${result.total_watermarks} watermark(s)`);
      } else {
        setWatermarks([]);
        setSelectedIds(new Set());
        setUploadProgress('No watermarks detected.');
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Detection failed');
    } finally {
      setLoading(false);
      setTimeout(() => setUploadProgress(null), 3000);
    }
  }, [originalFile]);

  const handleRemove = useCallback(async () => {
    if (!originalFile) return;
    const selectedWatermarks = watermarks.filter((w) => selectedIds.has(w.id));
    if (selectedWatermarks.length === 0) {
      setError('Select at least one watermark to remove.');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const result = await api.removeWatermarks(originalFile, selectedWatermarks, method);
      if (result.success && result.image_url) {
        setResultUrl(result.image_url);
        setResultMessage(result.message);
        setStep('result');
      } else {
        setError(result.message || 'Removal failed');
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Removal failed');
    } finally {
      setLoading(false);
    }
  }, [originalFile, watermarks, selectedIds, method]);

  const handleDownload = useCallback(async () => {
    if (!resultUrl) return;
    const token = localStorage.getItem('access_token');
    try {
      const response = await fetch(resultUrl, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (response.ok) {
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'watermark_removed.jpg';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }
    } catch {
      window.open(resultUrl, '_blank');
    }
  }, [resultUrl]);

  // Render image with watermark overlays
  const renderImageWithOverlays = () => {
    if (!originalUrl) return null;

    const iw = imageDimensions.width || 800;
    const ih = imageDimensions.height || 600;
    const maxDisplayW = 600;
    const scale = Math.min(1, maxDisplayW / iw);
    const displayW = iw * scale;
    const displayH = ih * scale;

    return (
      <div className="relative inline-block" style={{ width: displayW, height: displayH }}>
        <img
          src={originalUrl}
          alt="Original"
          className="max-w-full rounded-lg border border-slate-200"
          style={{ width: displayW, height: displayH, objectFit: 'contain' }}
        />
        {watermarks.map((wm) => {
          const isSelected = selectedIds.has(wm.id);
          const info = WATERTYPE_LABELS[wm.type] || { color: 'border-slate-400 bg-slate-50' };
          return (
            <div
              key={wm.id}
              onClick={() => toggleWatermark(wm.id)}
              className={`absolute border-2 cursor-pointer transition-all hover:opacity-80 ${
                isSelected
                  ? 'border-primary-500 bg-primary-500/15 shadow-lg'
                  : 'border-slate-300 bg-slate-300/10'
              }`}
              style={{
                left: wm.x * scale,
                top: wm.y * scale,
                width: Math.max(wm.width * scale, 10),
                height: Math.max(wm.height * scale, 10),
              }}
              title={`${info.label}: ${wm.label || 'Click to toggle'}`}
            >
              {isSelected && (
                <span className="absolute -top-5 left-0 text-xs font-bold px-1 rounded bg-primary-500 text-white whitespace-nowrap">
                  {WATERTYPE_LABELS[wm.type]?.icon || '?'} #{wm.id}
                </span>
              )}
            </div>
          );
        })}
      </div>
    );
  };

  // ── Render ───────────────────────────────────────────────────────────────

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Watermark Remover</h1>
          <p className="text-sm text-slate-500 mt-1">
            AI-powered watermark and logo removal — upload an image and let AI detect & remove unwanted overlays
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={() => router.push('/dashboard/tools')}>
          ← Back to Tools
        </Button>
      </div>

      <StepIndicator current={step} steps={[
        { id: 'upload' as Step, label: 'Upload' },
        { id: 'detect' as Step, label: 'Detect & Remove' },
        { id: 'result' as Step, label: 'Result' },
      ]} />

      {/* Progress messages */}
      {uploadProgress && (
        <div className={`px-4 py-3 rounded-lg text-sm ${
          uploadProgress.startsWith('✅') ? 'bg-green-50 text-green-700 border border-green-200' :
          uploadProgress.startsWith('❌') ? 'bg-red-50 text-red-700 border border-red-200' :
          'bg-primary-50 text-primary-700 border border-primary-200'
        }`}>{uploadProgress}</div>
      )}

      {/* Step: Upload */}
      {step === 'upload' && (
        <Card>
          <div className="text-center py-12 space-y-4">
            <div className="w-20 h-20 bg-primary-50 rounded-2xl flex items-center justify-center mx-auto">
              <svg className="w-10 h-10 text-primary-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <div>
              <h2 className="text-xl font-semibold text-slate-900">Upload an Image</h2>
              <p className="text-sm text-slate-500 mt-1 max-w-md mx-auto">
                Upload any image with watermarks, logos, stamps, or text overlays that you want to remove
              </p>
            </div>
            <div
              onClick={() => fileInputRef.current?.click()}
              className="border-2 border-dashed border-slate-300 rounded-xl px-8 py-10 max-w-lg mx-auto hover:border-primary-400 hover:bg-primary-50/30 cursor-pointer transition-all group"
            >
              <svg className="w-12 h-12 mx-auto text-slate-300 group-hover:text-primary-400 transition-colors mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
              <p className="text-sm text-slate-500 group-hover:text-primary-600 transition-colors">
                Click to upload or drag and drop
              </p>
              <p className="text-xs text-slate-400 mt-1">JPEG, PNG, WebP, TIFF, GIF — up to 20MB</p>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp,image/tiff,image/gif"
                className="hidden"
                onChange={handleFileSelect}
                disabled={loading}
              />
            </div>
          </div>
        </Card>
      )}

      {/* Step: Detect */}
      {step === 'detect' && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Image preview */}
          <Card className="lg:sticky lg:top-6 self-start">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-semibold text-slate-900">Image Preview</h3>
              {watermarks.length > 0 && (
                <span className="text-xs text-slate-500 bg-slate-100 px-2 py-0.5 rounded-full">
                  {selectedIds.size}/{watermarks.length} selected
                </span>
              )}
            </div>
            <div className="flex items-center justify-center min-h-[200px] bg-slate-50 rounded-lg p-2 overflow-auto">
              {originalUrl && renderImageWithOverlays()}
            </div>
            <p className="text-xs text-slate-400 mt-2 text-center">
              {watermarks.length > 0
                ? 'Colored regions show detected watermarks — click to toggle selection'
                : 'No watermarks detected'}
            </p>
          </Card>

          {/* Controls */}
          <div className="space-y-4">
            {/* Quick actions */}
            <div className="flex items-center gap-2 flex-wrap">
              <Button size="sm" variant="secondary" onClick={() => fileInputRef.current?.click()}>
                Change Image
              </Button>
              <Button size="sm" variant="ghost" onClick={handleDetectAgain} loading={loading}>
                Re-detect
              </Button>
              {watermarks.length > 0 && (
                <>
                  <Button size="sm" variant="ghost" onClick={selectAll}>Select All</Button>
                  <Button size="sm" variant="ghost" onClick={deselectAll}>Deselect All</Button>
                </>
              )}
            </div>

            {/* Error */}
            {error && (
              <div className="text-sm text-red-600 bg-red-50 border border-red-200 px-4 py-3 rounded-lg">{error}</div>
            )}

            {/* Watermark list */}
            {watermarks.length > 0 ? (
              <div className="space-y-3 max-h-[400px] overflow-y-auto pr-1">
                <h3 className="text-sm font-semibold text-slate-700">
                  Detected Watermarks ({watermarks.length})
                  <span className="text-xs font-normal text-slate-400 ml-1">— check which to remove</span>
                </h3>
                {watermarks.map((wm) => (
                  <WatermarkCard
                    key={wm.id}
                    wm={wm}
                    selected={selectedIds.has(wm.id)}
                    onToggle={() => toggleWatermark(wm.id)}
                  />
                ))}
              </div>
            ) : (
              <div className="text-center py-12 border-2 border-dashed border-slate-200 rounded-xl">
                <svg className="w-12 h-12 mx-auto text-slate-300 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <p className="text-sm text-slate-500">No watermarks detected</p>
                <p className="text-xs text-slate-400 mt-1">The AI found no watermarks. Try a different image or click Re-detect.</p>
              </div>
            )}

            {/* Inpainting method selector */}
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Inpainting Method</label>
              <select
                value={method}
                onChange={(e) => setMethod(e.target.value)}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="auto">Auto (recommended)</option>
                <option value="telea">Telea (faster, good for simple backgrounds)</option>
                <option value="ns">Navier-Stokes (better for complex backgrounds)</option>
              </select>
            </div>

            {/* Action button */}
            <Button
              onClick={handleRemove}
              disabled={loading || selectedIds.size === 0}
              loading={loading}
              className="w-full"
              variant="danger"
            >
              <svg className="w-4 h-4 mr-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              Remove {selectedIds.size} Watermark{selectedIds.size !== 1 ? 's' : ''}
            </Button>

            <p className="text-xs text-slate-400 text-center">
              AI will remove the selected watermarks using smart inpainting that fills in the background
            </p>
          </div>
        </div>
      )}

      {/* Step: Result */}
      {step === 'result' && resultUrl && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Before */}
            <Card>
              <h3 className="font-semibold text-slate-900 mb-3 flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-slate-200 flex items-center justify-center text-xs font-bold text-slate-500">1</span>
                Before
              </h3>
              <div className="bg-slate-50 rounded-lg p-2 flex items-center justify-center min-h-[200px]">
                {originalUrl && (
                  <img src={originalUrl} alt="Before" className="max-w-full max-h-96 rounded object-contain" />
                )}
              </div>
            </Card>

            {/* After */}
            <Card>
              <h3 className="font-semibold text-slate-900 mb-3 flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-green-500 flex items-center justify-center text-xs font-bold text-white">2</span>
                After
              </h3>
              <div className="bg-slate-50 rounded-lg p-2 flex items-center justify-center min-h-[200px]">
                <img src={resultUrl} alt="After" className="max-w-full max-h-96 rounded object-contain" />
              </div>
            </Card>
          </div>

          {/* Result message */}
          <div className="bg-green-50 border border-green-200 rounded-xl px-6 py-4 flex items-center gap-3">
            <div className="w-10 h-10 bg-green-100 rounded-full flex items-center justify-center flex-shrink-0">
              <svg className="w-5 h-5 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <div>
              <p className="font-medium text-green-800">{resultMessage}</p>
              <p className="text-sm text-green-600 mt-0.5">The watermarks have been removed. Download your cleaned image below.</p>
            </div>
          </div>

          {/* Actions */}
          <div className="flex gap-3">
            <Button onClick={handleDownload} className="flex-1">
              <svg className="w-4 h-4 mr-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
              </svg>
              Download Cleaned Image
            </Button>
            <Button variant="secondary" onClick={reset} className="flex-1">
              Remove More Watermarks
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
