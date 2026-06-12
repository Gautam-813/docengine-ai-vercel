'use client';

import { useState, useRef, useCallback, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Card, Button, Spinner } from '@/components/ui';
import { api } from '@/services/api';

// ── Types ──────────────────────────────────────────────────────────────────

interface TextRegion {
  region_id: number;
  text: string;
  x: number;
  y: number;
  width: number;
  height: number;
  font_size: string;
  font_style: string;
  font_name: string;
  font_confidence: string;
  text_color: string;
  background_type: string;
  background_description: string;
}

interface EditEntry {
  region_id: number;
  old_text: string;
  new_text: string;
  x: number;
  y: number;
  width: number;
  height: number;
  text_color: string;
  font_family: string;
  font_name: string;
  font_confidence: string;
}

interface FontSearchResult {
  family: string;
  category: string;
  variants: string[];
  subsets: string[];
  version: string;
  last_modified: string;
  download_urls: Record<string, string>;
  preview_url: string;
}

type EditorStep = 'upload' | 'detect' | 'edit' | 'result';

// ── Step Indicator ─────────────────────────────────────────────────────────

function StepIndicator({ current, steps }: { current: EditorStep; steps: { id: EditorStep; label: string }[] }) {
  const idx = steps.findIndex((s) => s.id === current);
  return (
    <div className="flex items-center gap-2 mb-6 flex-wrap">
      {steps.map((s, i) => (
        <div key={s.id} className="flex items-center gap-2">
          <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-colors ${
            i <= idx ? 'bg-primary-600 text-white' : 'bg-slate-200 text-slate-400'
          }`}>
            {i + 1}
          </div>
          <span className={`text-sm font-medium ${i <= idx ? 'text-primary-700' : 'text-slate-400'}`}>
            {s.label}
          </span>
          {i < steps.length - 1 && <div className={`w-8 h-0.5 hidden sm:block ${i < idx ? 'bg-primary-400' : 'bg-slate-200'}`} />}
        </div>
      ))}
    </div>
  );
}

// ── Color Picker ───────────────────────────────────────────────────────────

const COLOR_PRESETS = ['#000000', '#ffffff', '#ff0000', '#00aa00', '#0066ff', '#ff8800', '#8800ff', '#666666'];

// ── Available Fonts ────────────────────────────────────────────────────────
// Must match the FONT_MAP keys in backend/app/agents/image_editor_agent.py

const FONT_FAMILIES = [
  'Arial',
  'Arial Bold',
  'Arial Italic',
  'Times New Roman',
  'Times New Roman Bold',
  'Times New Roman Italic',
  'Courier New',
  'Courier New Bold',
  'Verdana',
  'Verdana Bold',
  'Georgia',
  'Georgia Bold',
  'Comic Sans MS',
  'Impact',
  'Trebuchet MS',
  'Tahoma',
  'Calibri',
  'Calibri Bold',
];

function FontPicker({ value, onChange }: { value: string; onChange: (f: string) => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-2.5 py-1.5 text-sm rounded-lg border border-slate-200 bg-white hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-primary-500 transition-colors"
      >
        <span style={{ fontFamily: value }}>{value}</span>
        <svg className={`w-4 h-4 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {open && (
        <div className="absolute z-20 mt-1 w-full bg-white border border-slate-200 rounded-lg shadow-lg max-h-48 overflow-y-auto">
          {FONT_FAMILIES.map((font) => (
            <button
              key={font}
              type="button"
              onClick={() => { onChange(font); setOpen(false); }}
              className={`w-full text-left px-3 py-1.5 text-sm hover:bg-primary-50 flex items-center gap-2 ${
                value === font ? 'bg-primary-50 text-primary-700 font-medium' : 'text-slate-700'
              }`}
            >
              <span className="w-4 h-4 rounded border border-slate-200 flex items-center justify-center flex-shrink-0">
                {value === font && (
                  <svg className="w-3 h-3 text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                  </svg>
                )}
              </span>
              <span style={{ fontFamily: font }}>{font}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function ColorPicker({ value, onChange }: { value: string; onChange: (c: string) => void }) {
  return (
    <div className="flex items-center gap-1.5 flex-wrap">
      {COLOR_PRESETS.map((c) => (
        <button
          key={c}
          onClick={() => onChange(c)}
          className={`w-5 h-5 rounded-full border-2 transition-transform hover:scale-110 ${
            value === c ? 'border-primary-500 scale-110' : 'border-slate-300'
          }`}
          style={{ backgroundColor: c }}
        />
      ))}
      <input
        type="color"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-6 h-6 rounded cursor-pointer border-0 p-0"
      />
    </div>
  );
}

// ── Main Page ──────────────────────────────────────────────────────────────

export default function ImageEditorPage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);

  // State
  const [step, setStep] = useState<EditorStep>('upload');
  const [originalFile, setOriginalFile] = useState<File | null>(null);
  const [originalUrl, setOriginalUrl] = useState<string>('');
  const [imageDimensions, setImageDimensions] = useState({ width: 0, height: 0 });
  const [textRegions, setTextRegions] = useState<TextRegion[]>([]);
  const [edits, setEdits] = useState<EditEntry[]>([]);
  const [resultUrl, setResultUrl] = useState<string>('');
  const [resultMessage, setResultMessage] = useState('');

  // UI state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedRegion, setSelectedRegion] = useState<number | null>(null);
  const [uploadProgress, setUploadProgress] = useState<string | null>(null);

  // Font search modal
  const [fontSearchModal, setFontSearchModal] = useState<{
    open: boolean;
    query: string;
    results: FontSearchResult[];
    loading: boolean;
    hasApiKey: boolean;
    message: string;
    targetRegionId: number | null;
  }>({
    open: false,
    query: '',
    results: [],
    loading: false,
    hasApiKey: true,
    message: '',
    targetRegionId: null,
  });

  const steps = [
    { id: 'upload' as EditorStep, label: 'Upload' },
    { id: 'detect' as EditorStep, label: 'Detect Text' },
    { id: 'edit' as EditorStep, label: 'Edit' },
    { id: 'result' as EditorStep, label: 'Result' },
  ];

  // Cleanup object URLs on unmount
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
    setTextRegions([]);
    setEdits([]);
    setResultUrl('');
    setResultMessage('');
    setError(null);
    setSelectedRegion(null);
    setUploadProgress(null);
  }, [originalUrl]);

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
    setUploadProgress(`Processing ${file.name}...`);

    if (originalUrl && originalUrl.startsWith('blob:')) URL.revokeObjectURL(originalUrl);
    const url = URL.createObjectURL(file);
    setOriginalUrl(url);
    setOriginalFile(file);

    const img = new Image();
    img.onload = () => {
      setImageDimensions({ width: img.width, height: img.height });
    };
    img.src = url;

    try {
      const result = await api.detectImageText(file);
      if (result.has_text && result.text_regions.length > 0) {
        setTextRegions(result.text_regions);
        setEdits(result.text_regions.map((r) => ({
          region_id: r.region_id,
          old_text: r.text,
          new_text: r.text,
          x: r.x,
          y: r.y,
          width: r.width,
          height: r.height,
          text_color: r.text_color || '#000000',
          font_family: 'Arial',
          font_name: r.font_name || '',
          font_confidence: r.font_confidence || 'low',
        })));
        setStep('edit');
        setUploadProgress(`✅ Found ${result.total_regions} text region(s)`);
      } else {
        setTextRegions([]);
        setEdits([]);
        setStep('edit');
        setUploadProgress('No text detected. You can still use "Remove Text" on selected areas.');
      }
    } catch (err) {
      const errorMsg = (err as { message?: string })?.message || 'Text detection failed';
      setError(errorMsg);
      setUploadProgress(`❌ Detection failed: ${errorMsg}`);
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
      const result = await api.detectImageText(originalFile);
      if (result.has_text && result.text_regions.length > 0) {
        setTextRegions(result.text_regions);
        setEdits(result.text_regions.map((r) => ({
          region_id: r.region_id,
          old_text: r.text,
          new_text: r.text,
          x: r.x,
          y: r.y,
          width: r.width,
          height: r.height,
          text_color: r.text_color || '#000000',
          font_family: 'Arial',
          font_name: r.font_name || '',
          font_confidence: r.font_confidence || 'low',
        })));
        setUploadProgress(`✅ Re-detected ${result.total_regions} text region(s)`);
      } else {
        setTextRegions([]);
        setEdits([]);
        setUploadProgress('No text detected.');
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Detection failed');
    } finally {
      setLoading(false);
      setTimeout(() => setUploadProgress(null), 3000);
    }
  }, [originalFile]);

  const handleEditChange = useCallback((regionId: number, newText: string) => {
    setEdits((prev) => prev.map((e) =>
      e.region_id === regionId ? { ...e, new_text: newText } : e
    ));
  }, []);

  const handleColorChange = useCallback((regionId: number, color: string) => {
    setEdits((prev) => prev.map((e) =>
      e.region_id === regionId ? { ...e, text_color: color } : e
    ));
  }, []);

  const handleFontChange = useCallback((regionId: number, font: string) => {
    setEdits((prev) => prev.map((e) =>
      e.region_id === regionId ? { ...e, font_family: font } : e
    ));
  }, []);

  const handleFontSearch = useCallback(async (fontName: string, regionId: number) => {
    setFontSearchModal((prev) => ({
      ...prev,
      open: true,
      query: fontName,
      loading: true,
      targetRegionId: regionId,
      message: 'Searching Google Fonts...',
    }));

    try {
      const result = await api.searchFont(fontName);
      setFontSearchModal((prev) => ({
        ...prev,
        loading: false,
        results: result.results,
        hasApiKey: result.has_api_key,
        message: result.message,
      }));
    } catch {
      setFontSearchModal((prev) => ({
        ...prev,
        loading: false,
        results: [],
        hasApiKey: true,
        message: 'Search failed. Opening Google Fonts instead.',
      }));
      // Fallback: open Google Fonts directly
      window.open(
        `https://fonts.google.com/?query=${encodeURIComponent(fontName)}`,
        '_blank',
        'noopener,noreferrer'
      );
    }
  }, []);

  const handleApplyEdits = useCallback(async () => {
    if (!originalFile) return;
    const changedEdits = edits.filter((e) => e.new_text !== e.old_text);
    if (changedEdits.length === 0) {
      setError('No changes made. Edit the text first.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await api.editImageText(originalFile, changedEdits);
      if (result.success && result.image_url) {
        setResultUrl(result.image_url);
        setResultMessage(result.message);
        setStep('result');
      } else {
        setError(result.message || 'Editing failed');
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Edit failed');
    } finally {
      setLoading(false);
    }
  }, [originalFile, edits]);

  const handleRemoveText = useCallback(async () => {
    if (!originalFile) return;
    const selectedRegions = selectedRegion !== null
      ? edits.filter((e) => e.region_id === selectedRegion)
      : edits;

    if (selectedRegions.length === 0) {
      setError('No regions selected to remove text from.');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const regions = selectedRegions.map((e) => ({
        x: e.x, y: e.y, width: e.width, height: e.height,
      }));
      const result = await api.removeImageText(originalFile, regions);
      if (result.success && result.image_url) {
        setResultUrl(result.image_url);
        setResultMessage(result.message);
        setStep('result');
      } else {
        setError(result.message || 'Text removal failed');
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Text removal failed');
    } finally {
      setLoading(false);
    }
  }, [originalFile, edits, selectedRegion]);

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
        a.download = 'edited_image.jpg';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }
    } catch {
      window.open(resultUrl, '_blank');
    }
  }, [resultUrl]);

  // ── Render image with region overlays ────────────────────────────────────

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
        {edits.map((edit) => {
          const isSelected = selectedRegion === edit.region_id;
          return (
            <div
              key={edit.region_id}
              onClick={() => setSelectedRegion(isSelected ? null : edit.region_id)}
              className={`absolute border-2 cursor-pointer transition-all hover:bg-primary-500/20 ${
                isSelected
                  ? 'border-primary-500 bg-primary-500/20 shadow-lg shadow-primary-500/30'
                  : edit.new_text !== edit.old_text
                  ? 'border-green-400 bg-green-400/10'
                  : 'border-amber-400 bg-amber-400/10'
              }`}
              style={{
                left: edit.x * scale,
                top: edit.y * scale,
                width: Math.max(edit.width * scale, 10),
                height: Math.max(edit.height * scale, 10),
              }}
              title={edit.old_text}
            >
              <span className={`absolute -top-5 left-0 text-xs font-bold px-1 rounded ${
                isSelected ? 'bg-primary-500 text-white' : 'bg-slate-700 text-white'
              }`}>
                #{edit.region_id}
              </span>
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
          <h1 className="text-2xl font-bold text-slate-900">Image Text Editor</h1>
          <p className="text-sm text-slate-500 mt-1">
            Upload an image, detect text with AI, edit or remove it seamlessly
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={() => router.push('/dashboard/tools')}>
          ← Back to Tools
        </Button>
      </div>

      <StepIndicator current={step} steps={steps} />

      {/* Progress messages */}
      {uploadProgress && (
        <div className={`px-4 py-3 rounded-lg text-sm ${
          uploadProgress.startsWith('✅')
            ? 'bg-green-50 text-green-700 border border-green-200'
            : uploadProgress.startsWith('❌')
            ? 'bg-red-50 text-red-700 border border-red-200'
            : 'bg-primary-50 text-primary-700 border border-primary-200'
        }`}>
          {uploadProgress}
        </div>
      )}

      {/* Step: Upload */}
      {step === 'upload' && (
        <Card>
          <div className="text-center py-12 space-y-4">
            <div className="w-20 h-20 bg-primary-50 rounded-2xl flex items-center justify-center mx-auto">
              <svg className="w-10 h-10 text-primary-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
            </div>
            <div>
              <h2 className="text-xl font-semibold text-slate-900">Upload an Image</h2>
              <p className="text-sm text-slate-500 mt-1 max-w-md mx-auto">
                Upload any image containing text — photos of signs, documents, screenshots, scanned pages, etc.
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

      {/* Step: Edit */}
      {(step === 'edit' || step === 'detect') && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Image preview */}
          <Card className="lg:sticky lg:top-6 self-start">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-semibold text-slate-900">Image Preview</h3>
              {textRegions.length > 0 && (
                <span className="text-xs text-slate-500 bg-slate-100 px-2 py-0.5 rounded-full">
                  {edits.filter((e) => e.new_text !== e.old_text).length} modified
                </span>
              )}
            </div>
            <div className="flex items-center justify-center min-h-[200px] bg-slate-50 rounded-lg p-2 overflow-auto">
              {originalUrl && renderImageWithOverlays()}
            </div>
            <p className="text-xs text-slate-400 mt-2 text-center">
              {selectedRegion !== null
                ? `Editing region #${selectedRegion} — click again to deselect`
                : textRegions.length > 0
                ? 'Click a highlighted region to edit its text or color'
                : 'No text regions detected'}
            </p>
          </Card>

          {/* Edit panel */}
          <div className="space-y-4">
            {/* Quick actions */}
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => fileInputRef.current?.click()}
              >
                Change Image
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={handleDetectAgain}
                loading={loading && step === 'detect'}
              >
                Re-detect Text
              </Button>
            </div>

            {/* Error */}
            {error && (
              <div className="text-sm text-red-600 bg-red-50 border border-red-200 px-4 py-3 rounded-lg">
                {error}
              </div>
            )}

            {/* Edit list */}
            {edits.length > 0 ? (
              <div className="space-y-3 max-h-[500px] overflow-y-auto pr-1">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-700">
                    Text Regions ({edits.length})
                  </h3>
                  <span className="text-xs text-slate-400">Click on image to select</span>
                </div>
                {edits.map((edit, i) => {
                  const isSelected = selectedRegion === edit.region_id;
                  const isModified = edit.new_text !== edit.old_text;
                  return (
                    <div
                      key={edit.region_id}
                      className={`border rounded-xl p-4 transition-all ${
                        isSelected
                          ? 'border-primary-400 bg-primary-50/50 shadow-sm'
                          : isModified
                          ? 'border-green-200 bg-green-50/30'
                          : 'border-slate-200 bg-white hover:border-slate-300'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                            isSelected ? 'bg-primary-600 text-white' : 'bg-slate-200 text-slate-600'
                          }`}>{i + 1}</span>
                          <span className="text-xs font-medium text-slate-500">Region #{edit.region_id}</span>
                          {isModified && (
                            <span className="text-xs bg-green-100 text-green-700 px-1.5 py-0.5 rounded font-medium">Edited</span>
                          )}
                        </div>
                        <button
                          onClick={() => setSelectedRegion(isSelected ? null : edit.region_id)}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium"
                        >
                          {isSelected ? 'Deselect' : 'Select'}
                        </button>
                      </div>

                      {/* Original text */}
                      <div className="mb-2">
                        <label className="block text-xs text-slate-400 font-medium mb-0.5">Original:</label>
                        <div className="text-sm text-slate-600 bg-slate-50 px-2.5 py-1.5 rounded-lg border border-slate-100">
                          {edit.old_text || '(empty)'}
                        </div>
                      </div>

                      {/* New text input */}
                      <div className="mb-2">
                        <label className="block text-xs text-slate-400 font-medium mb-0.5">New text:</label>
                        <input
                          type="text"
                          value={edit.new_text}
                          onChange={(e) => handleEditChange(edit.region_id, e.target.value)}
                          placeholder="Enter new text..."
                          className={`w-full px-2.5 py-1.5 text-sm rounded-lg border focus:outline-none focus:ring-2 focus:border-transparent ${
                            isModified
                              ? 'border-green-300 focus:ring-green-500'
                              : 'border-slate-200 focus:ring-primary-500'
                          }`}
                        />
                      </div>

                      {/* Font family */}
                      <div className="mb-2">
                        <label className="block text-xs text-slate-400 font-medium mb-0.5">Font:</label>
                        <FontPicker
                          value={edit.font_family}
                          onChange={(f) => handleFontChange(edit.region_id, f)}
                        />
                      </div>

                      {/* Text color */}
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-slate-400">Color:</span>
                        <ColorPicker
                          value={edit.text_color}
                          onChange={(c) => handleColorChange(edit.region_id, c)}
                        />
                      </div>

                      {/* Detected font + search */}
                      {edit.font_name && (
                        <div className="mt-2.5 pt-2.5 border-t border-slate-100">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2 min-w-0">
                              <svg className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 21h7a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v11m0 5l4.879-4.879m0 0a3 3 0 104.243-4.242 3 3 0 00-4.243 4.242z" />
                              </svg>
                              <span className="text-xs text-slate-500 truncate">
                                Detected: <span className="font-semibold text-slate-700" style={{ fontFamily: edit.font_name }}>{edit.font_name}</span>
                              </span>
                              <span className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full border ${
                                edit.font_confidence === 'high' ? 'text-green-600 bg-green-50 border-green-200'
                                : edit.font_confidence === 'medium' ? 'text-amber-600 bg-amber-50 border-amber-200'
                                : 'text-slate-400 bg-slate-50 border-slate-200'
                              }`}>
                                {edit.font_confidence}
                              </span>
                            </div>
                            <div className="flex gap-1 flex-shrink-0 ml-2">
                              <button
                                onClick={(e) => { e.stopPropagation(); window.open(`https://www.google.com/search?q=${encodeURIComponent(edit.font_name)}+font`, '_blank', 'noopener,noreferrer'); }}
                                title="Search on Google"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-primary-600 hover:bg-primary-50 transition-all"
                              >
                                <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                                </svg>
                              </button>
                              <button
                                onClick={(e) => { e.stopPropagation(); handleFontSearch(edit.font_name, edit.region_id); }}
                                title="Search Google Fonts for this font"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-all"
                              >
                                <span className="font-bold text-[10px]">Gf</span>
                              </button>
                              <button
                                onClick={(e) => { e.stopPropagation(); window.open(`https://www.myfonts.com/search/${encodeURIComponent(edit.font_name.replace(/ /g, '+'))}/`, '_blank', 'noopener,noreferrer'); }}
                                title="Search on MyFonts"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-purple-600 hover:bg-purple-50 transition-all"
                              >
                                <span className="font-bold text-[10px]">Mf</span>
                              </button>
                            </div>
                          </div>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              setEdits((prev) => prev.map((e2) =>
                                e2.region_id === edit.region_id ? { ...e2, font_family: edit.font_name } : e2
                              ));
                              setSelectedRegion(edit.region_id);
                            }}
                            className="mt-1.5 text-[11px] text-primary-600 hover:text-primary-700 font-medium flex items-center gap-1 transition-colors"
                          >
                            <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                            </svg>
                            Apply this font
                          </button>
                        </div>
                      )}

                      {/* Coordinates (collapsed) */}
                      <details className="mt-2">
                        <summary className="text-xs text-slate-400 cursor-pointer hover:text-slate-600">
                          Position & size
                        </summary>
                        <div className="grid grid-cols-2 gap-1 mt-1 text-xs text-slate-500">
                          <span>X: {edit.x}px</span>
                          <span>Y: {edit.y}px</span>
                          <span>W: {edit.width}px</span>
                          <span>H: {edit.height}px</span>
                        </div>
                      </details>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="text-center py-12 border-2 border-dashed border-slate-200 rounded-xl">
                <svg className="w-12 h-12 mx-auto text-slate-300 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
                <p className="text-sm text-slate-500">No text regions detected</p>
                <p className="text-xs text-slate-400 mt-1">Try uploading a different image or click "Re-detect Text"</p>
              </div>
            )}

            {/* Action buttons */}
            <div className="flex gap-3 pt-2">
              <Button
                onClick={handleApplyEdits}
                disabled={loading || edits.filter((e) => e.new_text !== e.old_text).length === 0}
                loading={loading}
                className="flex-1"
              >
                Apply Text Edits
              </Button>
              <Button
                variant="secondary"
                onClick={handleRemoveText}
                disabled={loading || edits.length === 0}
                loading={loading}
                className="flex-1"
              >
                {selectedRegion !== null ? 'Remove Selected Text' : 'Remove All Text'}
              </Button>
            </div>

            <p className="text-xs text-slate-400 text-center">
              AI will remove the old text using inpainting and render the new text seamlessly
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
                Original
              </h3>
              <div className="bg-slate-50 rounded-lg p-2 flex items-center justify-center min-h-[200px]">
                {originalUrl && (
                  <img src={originalUrl} alt="Original" className="max-w-full max-h-96 rounded object-contain" />
                )}
              </div>
            </Card>

            {/* After */}
            <Card>
              <h3 className="font-semibold text-slate-900 mb-3 flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-green-500 flex items-center justify-center text-xs font-bold text-white">2</span>
                Result
              </h3>
              <div className="bg-slate-50 rounded-lg p-2 flex items-center justify-center min-h-[200px]">
                <img src={resultUrl} alt="Edited" className="max-w-full max-h-96 rounded object-contain" />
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
              <p className="text-sm text-green-600 mt-0.5">The image has been processed and is ready to download.</p>
            </div>
          </div>

          {/* Actions */}
          <div className="flex gap-3">
            <Button onClick={handleDownload} className="flex-1">
              <svg className="w-4 h-4 mr-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
              </svg>
              Download Edited Image
            </Button>
            <Button variant="secondary" onClick={reset} className="flex-1">
              Start New Edit
            </Button>
          </div>
        </div>
      )}

      {/* Error banner (persistent outside edit) */}
      {error && step !== 'edit' && (
        <div className="fixed bottom-6 right-6 bg-red-50 border border-red-200 text-red-700 px-5 py-3 rounded-xl shadow-lg max-w-sm z-50 flex items-start gap-3">
          <svg className="w-5 h-5 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <div className="flex-1">
            <p className="text-sm font-medium">Error</p>
            <p className="text-xs mt-0.5">{error}</p>
          </div>
          <button onClick={() => setError(null)} className="text-red-400 hover:text-red-600">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
      )}

      {/* ── Font Search Modal ──────────────────────────────────────────────── */}
      {fontSearchModal.open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          {/* Backdrop */}
          <div
            className="absolute inset-0 bg-black/40 backdrop-blur-sm"
            onClick={() => setFontSearchModal((prev) => ({ ...prev, open: false }))}
          />

          {/* Modal */}
          <div className="relative bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[80vh] flex flex-col">
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 bg-blue-100 rounded-xl flex items-center justify-center">
                  <span className="font-bold text-sm text-blue-600">Gf</span>
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900">Google Fonts Search</h3>
                  <p className="text-xs text-slate-500">
                    Results for "<span className="font-medium text-slate-700">{fontSearchModal.query}</span>"
                  </p>
                </div>
              </div>
              <button
                onClick={() => setFontSearchModal((prev) => ({ ...prev, open: false }))}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-all"
              >
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            {/* Body */}
            <div className="flex-1 overflow-y-auto px-6 py-4">
              {/* Loading state */}
              {fontSearchModal.loading && (
                <div className="flex flex-col items-center justify-center py-12 gap-3">
                  <div className="w-8 h-8 border-2 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
                  <p className="text-sm text-slate-500">Searching Google Fonts...</p>
                </div>
              )}

              {/* No API key */}
              {!fontSearchModal.loading && !fontSearchModal.hasApiKey && (
                <div className="text-center py-8">
                  <div className="w-14 h-14 bg-amber-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
                    <svg className="w-7 h-7 text-amber-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
                    </svg>
                  </div>
                  <h4 className="font-semibold text-slate-900 mb-1">API Key Required</h4>
                  <p className="text-sm text-slate-500 max-w-md mx-auto">
                    Add <code className="bg-slate-100 px-1.5 py-0.5 rounded text-xs font-mono">GOOGLE_FONTS_API_KEY</code> to your .env file to enable rich font search.
                  </p>
                  <button
                    onClick={() => {
                      window.open(
                        `https://fonts.google.com/?query=${encodeURIComponent(fontSearchModal.query)}`,
                        '_blank',
                        'noopener,noreferrer'
                      );
                    }}
                    className="mt-4 text-sm text-primary-600 hover:text-primary-700 font-medium"
                  >
                    Open Google Fonts in browser →
                  </button>
                </div>
              )}

              {/* Results */}
              {!fontSearchModal.loading && fontSearchModal.hasApiKey && (
                <>
                  {fontSearchModal.results.length === 0 ? (
                    <div className="text-center py-8">
                      <div className="w-14 h-14 bg-slate-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
                        <svg className="w-7 h-7 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                      </div>
                      <h4 className="font-semibold text-slate-900 mb-1">No Results</h4>
                      <p className="text-sm text-slate-500">
                        No fonts found matching "{fontSearchModal.query}".
                      </p>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      <p className="text-xs text-slate-400 font-medium">
                        Found {fontSearchModal.total} result{fontSearchModal.total !== 1 ? 's' : ''} — click to preview or apply
                      </p>
                      {fontSearchModal.results.map((font) => (
                        <div
                          key={font.family}
                          className="border border-slate-200 rounded-xl p-4 hover:border-blue-300 hover:bg-blue-50/30 transition-all group"
                        >
                          <div className="flex items-start justify-between gap-3">
                            <div className="min-w-0 flex-1">
                              {/* Font name */}
                              <h4 className="font-semibold text-slate-900 text-base" style={{ fontFamily: font.family }}>
                                {font.family}
                              </h4>
                              {/* Category badge */}
                              <div className="flex items-center gap-2 mt-1 flex-wrap">
                                {font.category && (
                                  <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-blue-50 text-blue-600 border border-blue-200">
                                    {font.category}
                                  </span>
                                )}
                                <span className="text-[10px] text-slate-400">
                                  {font.variants.length} variant{font.variants.length !== 1 ? 's' : ''}
                                </span>
                                <span className="text-[10px] text-slate-400">
                                  {font.subsets.length} subset{font.subsets.length !== 1 ? 's' : ''}
                                </span>
                              </div>
                              {/* Variants */}
                              {font.variants.length > 0 && (
                                <div className="flex flex-wrap gap-1 mt-2">
                                  {font.variants.slice(0, 6).map((v) => (
                                    <span key={v} className="text-[10px] px-1.5 py-0.5 bg-slate-50 border border-slate-200 rounded text-slate-500">
                                      {v}
                                    </span>
                                  ))}
                                  {font.variants.length > 6 && (
                                    <span className="text-[10px] text-slate-400 px-1.5">+{font.variants.length - 6} more</span>
                                  )}
                                </div>
                              )}
                            </div>
                            {/* Action buttons */}
                            <div className="flex flex-col gap-1.5 flex-shrink-0">
                              <button
                                onClick={() => {
                                  setEdits((prev) => prev.map((e) =>
                                    e.region_id === fontSearchModal.targetRegionId
                                      ? { ...e, font_family: font.family }
                                      : e
                                  ));
                                  setFontSearchModal((prev) => ({ ...prev, open: false }));
                                }}
                                className="px-3 py-1.5 text-xs font-medium bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
                              >
                                Apply
                              </button>
                              <button
                                onClick={() => {
                                  window.open(font.preview_url, '_blank', 'noopener,noreferrer');
                                }}
                                className="px-3 py-1.5 text-xs font-medium text-slate-600 bg-slate-100 rounded-lg hover:bg-slate-200 transition-colors"
                              >
                                Preview
                              </button>
                            </div>
                          </div>
                          {/* Preview text */}
                          <div className="mt-3 pt-3 border-t border-slate-100">
                            <p
                              className="text-sm text-slate-500 truncate"
                              style={{ fontFamily: font.family }}
                            >
                              The quick brown fox jumps over the lazy dog — 1234567890
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-3 border-t border-slate-200 flex items-center justify-between">
              <p className="text-xs text-slate-400">
                {fontSearchModal.loading
                  ? 'Searching...'
                  : fontSearchModal.hasApiKey
                  ? `Powered by Google Fonts API`
                  : 'No API key configured'}
              </p>
              <button
                onClick={() => setFontSearchModal((prev) => ({ ...prev, open: false }))}
                className="text-sm text-slate-500 hover:text-slate-700 font-medium"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
