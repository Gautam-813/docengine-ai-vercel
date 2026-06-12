'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { Card, Button, Spinner } from '@/components/ui';
import { api } from '@/services/api';

// ── Types ──────────────────────────────────────────────────────────────────

interface Document {
  id: string;
  name: string;
  document_type?: string;
}

type ToolId = 'compress' | 'merge' | 'split' | 'rotate' | 'delete-pages' | 'pdf-to-image' | 'image-to-pdf' | 'ocr' | 'handwriting' | 'forms' | 'profiles' | 'image-editor' | 'watermark' | 'docling';

interface ToolDef {
  id: ToolId;
  title: string;
  description: string;
  icon: JSX.Element;
}

const tools: ToolDef[] = [
  {
    id: 'compress',
    title: 'Compress PDF',
    description: 'Reduce file size while maintaining quality',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
      </svg>
    ),
  },
  {
    id: 'merge',
    title: 'Merge PDF',
    description: 'Combine multiple PDFs into one document',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 7v8a2 2 0 002 2h6M8 7V5a2 2 0 012-2h4.586a1 1 0 01.707.293l4.414 4.414a1 1 0 01.293.707V15a2 2 0 01-2 2h-2M8 7H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2v-2" />
      </svg>
    ),
  },
  {
    id: 'split',
    title: 'Split PDF',
    description: 'Extract pages into separate PDF files',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 5a1 1 0 011-1h4a1 1 0 011 1v14a1 1 0 01-1 1H5a1 1 0 01-1-1V5zm10 0a1 1 0 011-1h4a1 1 0 011 1v14a1 1 0 01-1 1h-4a1 1 0 01-1-1V5z" />
      </svg>
    ),
  },
  {
    id: 'rotate',
    title: 'Rotate PDF',
    description: 'Rotate individual pages or entire document',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
      </svg>
    ),
  },
  {
    id: 'delete-pages',
    title: 'Delete Pages',
    description: 'Remove unwanted pages from your document',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
      </svg>
    ),
  },
  {
    id: 'pdf-to-image',
    title: 'PDF to Image',
    description: 'Convert PDF pages to high-quality images',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
      </svg>
    ),
  },
  {
    id: 'image-to-pdf',
    title: 'Image to PDF',
    description: 'Convert images to PDF documents',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
      </svg>
    ),
  },
  {
    id: 'ocr',
    title: 'OCR Text Extraction',
    description: 'Extract text from scanned documents and images',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
      </svg>
    ),
  },
  {
    id: 'handwriting',
    title: 'Handwriting Recognition',
    description: 'Read and convert handwritten text to digital text',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" />
      </svg>
    ),
  },
  {
    id: 'forms',
    title: 'Smart Form Fill',
    description: 'Detect form fields and auto-fill with profile data',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
      </svg>
    ),
  },
  {
    id: 'profiles',
    title: 'User Profiles',
    description: 'Manage reusable form data profiles',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
      </svg>
    ),
  },
  {
    id: 'image-editor',
    title: 'Edit Text in Image',
    description: 'Detect and edit text in images using AI — like Photext',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
      </svg>
    ),
  },
  {
    id: 'watermark',
    title: 'Remove Watermark',
    description: 'Remove watermarks, logos, and stamps from images using AI',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
  },
  {
    id: 'docling',
    title: 'Convert to Markdown',
    description: 'Convert PDFs, Word docs, and images to clean LLM-ready Markdown using IBM Docling',
    icon: (
      <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
      </svg>
    ),
  },
];

// ── Modal Components ───────────────────────────────────────────────────────

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}

function Modal({ open, onClose, title, children }: ModalProps) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative bg-white rounded-xl shadow-xl border border-slate-200 max-w-lg w-full mx-4 max-h-[85vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
          <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600 transition-colors">
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div className="px-6 py-4">{children}</div>
      </div>
    </div>
  );
}

// ── Individual Tool Forms ──────────────────────────────────────────────────

function CompressForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [quality, setQuality] = useState('medium');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ ratio: number; original: number; compressed: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.compressPdf({ document_id: selectedId, quality });
      setResult({ ratio: res.compression_ratio, original: res.original_size, compressed: res.compressed_size });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Compression failed');
    } finally {
      setLoading(false);
    }
  };

  const formatBytes = (b: number) => {
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">Choose a document...</option>
          {documents.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Quality</label>
        <select
          value={quality}
          onChange={(e) => setQuality(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="low">Low (smaller file)</option>
          <option value="medium">Medium (balanced)</option>
          <option value="high">High (better quality)</option>
        </select>
      </div>
      <Button onClick={handleSubmit} disabled={!selectedId || loading} loading={loading} className="w-full">
        Compress
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3 space-y-1">
          <p className="text-sm text-green-800 font-medium">✓ Compressed successfully</p>
          <p className="text-xs text-green-700">
            {formatBytes(result.original)} → {formatBytes(result.compressed)} ({result.ratio}% reduction)
          </p>
        </div>
      )}
    </div>
  );
}

function MergeForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ document_id: string; page_count: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const toggleDoc = (id: string) => {
    setSelectedIds((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]);
  };

  const handleSubmit = async () => {
    if (selectedIds.length < 2) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.mergePdfs({ document_ids: selectedIds });
      setResult({ document_id: res.document_id, page_count: res.page_count });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Merge failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-500">Select at least 2 documents to merge (order matters).</p>
      <div className="max-h-48 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100">
        {documents.map((d) => (
          <label key={d.id} className="flex items-center gap-3 px-3 py-2 hover:bg-slate-50 cursor-pointer">
            <input
              type="checkbox"
              checked={selectedIds.includes(d.id)}
              onChange={() => toggleDoc(d.id)}
              className="rounded text-primary-600 focus:ring-primary-500"
            />
            <span className="text-sm text-slate-700 truncate">{d.name}</span>
          </label>
        ))}
      </div>
      <Button onClick={handleSubmit} disabled={selectedIds.length < 2 || loading} loading={loading} className="w-full">
        Merge {selectedIds.length} Document{selectedIds.length !== 1 ? 's' : ''}
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
          <p className="text-sm text-green-800 font-medium">✓ Merged successfully</p>
          <p className="text-xs text-green-700 mt-1">{result.page_count} pages in combined document</p>
          <p className="text-xs text-green-600 mt-0.5">You can find it in your documents list.</p>
        </div>
      )}
    </div>
  );
}

function SplitForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [mode, setMode] = useState<'all' | 'range'>('all');
  const [pageInput, setPageInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ count: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const parsePages = (input: string): number[] => {
    const parts = input.split(',').map((s) => s.trim()).filter(Boolean);
    const pages: number[] = [];
    for (const part of parts) {
      const rangeMatch = part.match(/^(\d+)-(\d+)$/);
      if (rangeMatch) {
        const start = parseInt(rangeMatch[1], 10);
        const end = parseInt(rangeMatch[2], 10);
        for (let i = Math.min(start, end); i <= Math.max(start, end); i++) {
          pages.push(i);
        }
      } else {
        const n = parseInt(part, 10);
        if (!isNaN(n) && n > 0) pages.push(n);
      }
    }
    return [...new Set(pages)].sort((a, b) => a - b);
  };

  const handleSubmit = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const pages = mode === 'range' ? parsePages(pageInput) : undefined;
      if (mode === 'range' && (!pages || pages.length === 0)) {
        throw new Error('Enter valid page numbers');
      }
      const res = await api.splitPdf({ document_id: selectedId, pages });
      setResult({ count: res.count });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Split failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">Choose a document...</option>
          {documents.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
      </div>
      <div className="flex gap-3">
        <label className={`flex-1 flex items-center gap-2 border rounded-lg px-3 py-2 cursor-pointer ${mode === 'all' ? 'border-primary-500 bg-primary-50' : 'border-slate-300'}`}>
          <input type="radio" name="split-mode" checked={mode === 'all'} onChange={() => setMode('all')} className="text-primary-600" />
          <span className="text-sm text-slate-700">All pages</span>
        </label>
        <label className={`flex-1 flex items-center gap-2 border rounded-lg px-3 py-2 cursor-pointer ${mode === 'range' ? 'border-primary-500 bg-primary-50' : 'border-slate-300'}`}>
          <input type="radio" name="split-mode" checked={mode === 'range'} onChange={() => setMode('range')} className="text-primary-600" />
          <span className="text-sm text-slate-700">Specific pages</span>
        </label>
      </div>
      {mode === 'range' && (
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Page numbers</label>
          <input
            type="text"
            value={pageInput}
            onChange={(e) => setPageInput(e.target.value)}
            placeholder="e.g. 1,3,5-7"
            className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
          <p className="text-xs text-slate-500 mt-1">Enter page numbers or ranges (e.g. 1-5) separated by commas.</p>
        </div>
      )}
      <Button onClick={handleSubmit} disabled={!selectedId || loading} loading={loading} className="w-full">
        Split
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
          <p className="text-sm text-green-800 font-medium">✓ Split into {result.count} document{result.count !== 1 ? 's' : ''}</p>
          <p className="text-xs text-green-600 mt-1">Find them in your documents list.</p>
        </div>
      )}
    </div>
  );
}

function RotateForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [rotation, setRotation] = useState(90);
  const [mode, setMode] = useState<'all' | 'range'>('all');
  const [pageInput, setPageInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ rotated_pages: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const parsePages = (input: string): number[] => {
    const parts = input.split(',').map((s) => s.trim()).filter(Boolean);
    const pages: number[] = [];
    for (const part of parts) {
      const rangeMatch = part.match(/^(\d+)-(\d+)$/);
      if (rangeMatch) {
        const start = parseInt(rangeMatch[1], 10);
        const end = parseInt(rangeMatch[2], 10);
        for (let i = Math.min(start, end); i <= Math.max(start, end); i++) {
          pages.push(i);
        }
      } else {
        const n = parseInt(part, 10);
        if (!isNaN(n) && n > 0) pages.push(n);
      }
    }
    return [...new Set(pages)].sort((a, b) => a - b);
  };

  const handleSubmit = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const pages = mode === 'range' ? parsePages(pageInput) : [];
      if (mode === 'range' && pages.length === 0) {
        throw new Error('Enter valid page numbers');
      }
      const res = await api.rotatePdf({ document_id: selectedId, pages, rotation });
      setResult({ rotated_pages: res.rotated_pages });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Rotation failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">Choose a document...</option>
          {documents.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Rotation</label>
        <div className="grid grid-cols-3 gap-2">
          {[
            { value: 90, label: '90°', icon: '↻' },
            { value: 180, label: '180°', icon: '↻' },
            { value: 270, label: '270°', icon: '↺' },
          ].map((opt) => (
            <button
              key={opt.value}
              onClick={() => setRotation(opt.value)}
              className={`flex flex-col items-center gap-1 border rounded-lg px-3 py-3 transition-colors ${
                rotation === opt.value
                  ? 'border-primary-500 bg-primary-50 text-primary-700'
                  : 'border-slate-300 text-slate-600 hover:bg-slate-50'
              }`}
            >
              <span className="text-lg">{opt.icon}</span>
              <span className="text-xs font-medium">{opt.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Page range */}
      <div className="flex gap-3">
        <label className={`flex-1 flex items-center gap-2 border rounded-lg px-3 py-2 cursor-pointer ${mode === 'all' ? 'border-primary-500 bg-primary-50' : 'border-slate-300'}`}>
          <input type="radio" name="rotate-mode" checked={mode === 'all'} onChange={() => setMode('all')} className="text-primary-600" />
          <span className="text-sm text-slate-700">All pages</span>
        </label>
        <label className={`flex-1 flex items-center gap-2 border rounded-lg px-3 py-2 cursor-pointer ${mode === 'range' ? 'border-primary-500 bg-primary-50' : 'border-slate-300'}`}>
          <input type="radio" name="rotate-mode" checked={mode === 'range'} onChange={() => setMode('range')} className="text-primary-600" />
          <span className="text-sm text-slate-700">Specific pages</span>
        </label>
      </div>
      {mode === 'range' && (
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Page numbers</label>
          <input
            type="text"
            value={pageInput}
            onChange={(e) => setPageInput(e.target.value)}
            placeholder="e.g. 1,3,5-7"
            className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
          <p className="text-xs text-slate-500 mt-1">Enter page numbers or ranges (e.g. 1-5).</p>
        </div>
      )}
      <Button onClick={handleSubmit} disabled={!selectedId || loading} loading={loading} className="w-full">
        Rotate {mode === 'all' ? 'All Pages' : 'Selected Pages'}
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
          <p className="text-sm text-green-800 font-medium">✓ Rotated {result.rotated_pages} page{result.rotated_pages !== 1 ? 's' : ''}</p>
        </div>
      )}
    </div>
  );
}

function DeletePagesForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [pageInput, setPageInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ remaining: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!selectedId || !pageInput.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const pages = pageInput.split(',').map((s) => parseInt(s.trim())).filter((n) => !isNaN(n) && n > 0);
      if (pages.length === 0) throw new Error('Enter valid page numbers');
      const res = await api.deletePdfPages({ document_id: selectedId, pages });
      setResult({ remaining: res.pages_remaining });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Delete failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-amber-600 bg-amber-50 px-3 py-2 rounded-lg flex items-center gap-2">
        <svg className="w-4 h-4 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
        </svg>
        This action cannot be undone. Make sure you have a backup.
      </p>
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">Choose a document...</option>
          {documents.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Pages to Delete</label>
        <input
          type="text"
          value={pageInput}
          onChange={(e) => setPageInput(e.target.value)}
          placeholder="e.g. 2,5,8"
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        />
        <p className="text-xs text-slate-500 mt-1">Enter page numbers separated by commas.</p>
      </div>
      <Button onClick={handleSubmit} disabled={!selectedId || !pageInput.trim() || loading} loading={loading} className="w-full" variant="danger">
        Delete Pages
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
          <p className="text-sm text-green-800 font-medium">✓ Pages deleted</p>
          <p className="text-xs text-green-700 mt-1">{result.remaining} page{result.remaining !== 1 ? 's' : ''} remaining</p>
        </div>
      )}
    </div>
  );
}

function PdfToImageForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [dpi, setDpi] = useState(200);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ count: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.pdfToImage({ document_id: selectedId, dpi });
      setResult({ count: res.count });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Conversion failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">Choose a document...</option>
          {documents.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">DPI</label>
        <select
          value={dpi}
          onChange={(e) => setDpi(Number(e.target.value))}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value={150}>150 DPI (draft)</option>
          <option value={200}>200 DPI (standard)</option>
          <option value={300}>300 DPI (high quality)</option>
        </select>
      </div>
      <Button onClick={handleSubmit} disabled={!selectedId || loading} loading={loading} className="w-full">
        Convert to Images
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
          <p className="text-sm text-green-800 font-medium">✓ Converted {result.count} page{result.count !== 1 ? 's' : ''} to images</p>
        </div>
      )}
    </div>
  );
}

function ImageToPdfForm({ onClose }: { onClose: () => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{ page_count: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFiles(Array.from(e.target.files));
    }
  };

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = async () => {
    if (files.length === 0) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.imageToPdf(files);
      setResult({ page_count: res.page_count });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Conversion failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div
        onClick={() => fileInputRef.current?.click()}
        className="border-2 border-dashed border-slate-300 rounded-xl px-6 py-8 text-center hover:border-primary-400 hover:bg-primary-50/30 cursor-pointer transition-colors"
      >
        <svg className="w-10 h-10 mx-auto text-slate-400 mb-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
        </svg>
        <p className="text-sm text-slate-500">Click to upload images</p>
        <p className="text-xs text-slate-400 mt-1">PNG, JPG, TIFF</p>
        <input
          ref={fileInputRef}
          type="file"
          accept=".png,.jpg,.jpeg,.tiff,.tif"
          multiple
          className="hidden"
          onChange={handleFileChange}
        />
      </div>

      {files.length > 0 && (
        <div className="space-y-1.5">
          {files.map((file, i) => (
            <div key={i} className="flex items-center justify-between bg-slate-50 px-3 py-2 rounded-lg">
              <span className="text-sm text-slate-700 truncate flex-1">{file.name}</span>
              <button onClick={() => removeFile(i)} className="text-slate-400 hover:text-red-500 ml-2">
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          ))}
        </div>
      )}

      <Button onClick={handleSubmit} disabled={files.length === 0 || loading} loading={loading} className="w-full">
        Convert {files.length > 0 ? `${files.length} Image${files.length !== 1 ? 's' : ''}` : ''} to PDF
      </Button>
      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      {result && (
        <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
          <p className="text-sm text-green-800 font-medium">✓ Created PDF with {result.page_count} page{result.page_count !== 1 ? 's' : ''}</p>
          <p className="text-xs text-green-600 mt-1">Find it in your documents list.</p>
        </div>
      )}
    </div>
  );
}

// ── OCR Form ─────────────────────────────────────────────────────────────────

function OcrForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [engine, setEngine] = useState('auto');
  const [language, setLanguage] = useState('eng');
  const [loading, setLoading] = useState(false);
  const [searchableLoading, setSearchableLoading] = useState(false);
  const [result, setResult] = useState<{
    page_count: number;
    text_pages: Array<{ page: number; text: string; blocks: Array<{ text: string; x: number; y: number; width: number; height: number; confidence: number }> }>;
    engine_used: string;
    searchable_pdf_url: string;
  } | null>(null);
  const [detectResult, setDetectResult] = useState<{ is_scanned: boolean; has_text: boolean; confidence: number; recommendation: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleDetect = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setDetectResult(null);
    try {
      const res = await api.detectScan(selectedId);
      setDetectResult(res);
    } catch (err) {
      setError((err as { message?: string })?.message || 'Detection failed');
    } finally {
      setLoading(false);
    }
  };

  const handleProcess = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.processOcr({ document_id: selectedId, engine, language });
      setResult(res);
    } catch (err) {
      setError((err as { message?: string })?.message || 'OCR processing failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSearchablePdf = async () => {
    if (!selectedId) return;
    setSearchableLoading(true);
    setError(null);
    try {
      const res = await api.createSearchablePdf(selectedId);
      if (res.download_url) {
        // Fetch with auth headers like export handler does
        const token = localStorage.getItem('access_token');
        const dlResponse = await fetch(res.download_url, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (dlResponse.ok) {
          const blob = await dlResponse.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'searchable.pdf';
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          URL.revokeObjectURL(url);
        }
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Searchable PDF creation failed');
    } finally {
      setSearchableLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <div className="flex gap-2">
          <select
            value={selectedId}
            onChange={(e) => { setSelectedId(e.target.value); setDetectResult(null); setResult(null); }}
            className="flex-1 border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="">Choose a document...</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <button
            onClick={handleDetect}
            disabled={!selectedId || loading}
            className="px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-700 hover:bg-slate-50 transition-colors disabled:opacity-50"
          >
            Detect
          </button>
        </div>
      </div>

      {detectResult && (
        <div className={`px-3 py-2 rounded-lg text-sm ${
          detectResult.is_scanned ? 'bg-amber-50 text-amber-800 border border-amber-200' : 'bg-green-50 text-green-800 border border-green-200'
        }`}>
          <div className="flex items-center gap-2">
            <span>{detectResult.is_scanned ? '📄' : '📃'}</span>
            <span className="font-medium">{detectResult.is_scanned ? 'Scanned Document' : 'Digital Document'}</span>
          </div>
          <p className="text-xs mt-1">{detectResult.recommendation}</p>
          {detectResult.has_text && (
            <p className="text-xs mt-0.5">✓ Text already extractable — no OCR needed</p>
          )}
        </div>
      )}

      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">OCR Engine</label>
        <select
          value={engine}
          onChange={(e) => setEngine(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="auto">Auto (AI Vision → PaddleOCR → Tesseract)</option>
          <option value="ai">AI Vision (GPT-4o / Claude)</option>
          <option value="paddle">PaddleOCR (high-accuracy, local)</option>
          <option value="tesseract">Tesseract (local)</option>
        </select>
        <p className="text-xs text-slate-500 mt-1">AI Vision requires OpenAI or Anthropic API key</p>
      </div>

      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Language</label>
        <select
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="eng">English</option>
          <option value="fra">French</option>
          <option value="deu">German</option>
          <option value="spa">Spanish</option>
          <option value="ita">Italian</option>
          <option value="por">Portuguese</option>
          <option value="nld">Dutch</option>
          <option value="rus">Russian</option>
          <option value="ara">Arabic</option>
          <option value="chi_sim">Chinese (Simplified)</option>
          <option value="jpn">Japanese</option>
          <option value="kor">Korean</option>
        </select>
      </div>

      <Button onClick={handleProcess} disabled={!selectedId || loading} loading={loading} className="w-full">
        Extract Text
      </Button>

      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}

      {result && (
        <div className="space-y-3">
          <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
            <p className="text-sm text-green-800 font-medium">✓ OCR Complete</p>
            <p className="text-xs text-green-700 mt-1">
              Extracted text from {result.page_count} page(s) using {result.engine_used}
            </p>
          </div>

          {/* Text preview */}
          <div className="max-h-60 overflow-y-auto border border-slate-200 rounded-lg p-3 bg-white">
            <pre className="text-xs text-slate-700 whitespace-pre-wrap font-sans leading-relaxed">
              {result.text_pages.map((p) => (
                <div key={p.page}>
                  <div className="text-xs font-semibold text-slate-400 mb-1">--- Page {p.page} ---</div>
                  <div className="mb-3">{p.text || '(No text extracted)'}</div>
                </div>
              ))}
            </pre>
          </div>

          {/* Searchable PDF button */}
          {result.searchable_pdf_url ? (
            <button
              onClick={() => {
                const token = localStorage.getItem('access_token');
                window.open(result.searchable_pdf_url, '_blank');
              }}
              className="w-full py-2 border border-primary-300 text-primary-700 rounded-lg text-sm font-medium hover:bg-primary-50 transition-colors"
            >
              Download Searchable PDF
            </button>
          ) : (
            <button
              onClick={handleSearchablePdf}
              disabled={searchableLoading}
              className="w-full py-2 border border-slate-300 text-slate-600 rounded-lg text-sm font-medium hover:bg-slate-50 transition-colors disabled:opacity-50"
            >
              {searchableLoading ? 'Creating...' : 'Create Searchable PDF'}
            </button>
          )}
        </div>
      )}
    </div>
  );
}


// ── Handwriting Form ─────────────────────────────────────────────────────────

function HandwritingForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{
    blocks: Array<{ id: string; page: number; text: string; corrected_text: string; confidence: number; style: string; is_crossed_out: boolean }>;
    total_text: string;
    engine_used: string;
  } | null>(null);
  const [detectResult, setDetectResult] = useState<{ has_handwriting: boolean; block_count: number; message: string } | null>(null);
  const [summaryResult, setSummaryResult] = useState<{ summary: string; word_count: number; key_points: string[] } | null>(null);
  const [correcting, setCorrecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleDetect = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setDetectResult(null);
    try {
      const res = await api.detectHandwriting(selectedId);
      setDetectResult(res);
    } catch (err) {
      setError((err as { message?: string })?.message || 'Detection failed');
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyze = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    setSummaryResult(null);
    try {
      const res = await api.analyzeHandwriting({ document_id: selectedId });
      setResult(res);
    } catch (err) {
      setError((err as { message?: string })?.message || 'Analysis failed');
    } finally {
      setLoading(false);
    }
  };

  const handleCorrect = async () => {
    if (!result || !result.blocks.length) return;
    setCorrecting(true);
    setError(null);
    try {
      const res = await api.correctHandwriting({
        document_id: selectedId,
        blocks: result.blocks.map((b) => ({
          id: b.id,
          page: b.page,
          text: b.text,
          x: 0, y: 0, width: 0, height: 0,
          confidence: b.confidence,
          style: b.style,
          is_crossed_out: b.is_crossed_out,
          has_corrections: false,
        })),
      });
      // Update blocks with corrected text
      setResult((prev) => {
        if (!prev) return prev;
        const correctedBlocks = res.blocks as Array<{ id: string; text: string; corrected_text: string }>;
        return {
          ...prev,
          blocks: prev.blocks.map((b) => {
            const corrected = correctedBlocks.find((cb: { id: string }) => cb.id === b.id);
            return corrected ? { ...b, corrected_text: corrected.corrected_text || b.text } : b;
          }),
        };
      });
    } catch (err) {
      setError((err as { message?: string })?.message || 'Correction failed');
    } finally {
      setCorrecting(false);
    }
  };

  const handleSummarize = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setSummaryResult(null);
    try {
      const res = await api.summarizeHandwriting(selectedId);
      setSummaryResult(res);
    } catch (err) {
      setError((err as { message?: string })?.message || 'Summarization failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <div className="flex gap-2">
          <select
            value={selectedId}
            onChange={(e) => { setSelectedId(e.target.value); setDetectResult(null); setResult(null); setSummaryResult(null); }}
            className="flex-1 border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="">Choose a document...</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <button
            onClick={handleDetect}
            disabled={!selectedId || loading}
            className="px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-700 hover:bg-slate-50 transition-colors disabled:opacity-50"
          >
            Detect
          </button>
        </div>
      </div>

      {detectResult && (
        <div className={`px-3 py-2 rounded-lg text-sm ${
          detectResult.has_handwriting ? 'bg-amber-50 text-amber-800 border border-amber-200' : 'bg-green-50 text-green-800 border border-green-200'
        }`}>
          <div className="flex items-center gap-2">
            <span>{detectResult.has_handwriting ? '✍️' : '📃'}</span>
            <span className="font-medium">
              {detectResult.has_handwriting ? `Handwriting detected (${detectResult.block_count} blocks)` : 'No handwriting found'}
            </span>
          </div>
          <p className="text-xs mt-1">{detectResult.message}</p>
        </div>
      )}

      <div className="flex gap-2">
        <button
          onClick={handleAnalyze}
          disabled={!selectedId || loading}
          className="flex-1 py-2 bg-primary-600 text-white text-sm font-medium rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50"
        >
          {loading ? 'Processing...' : 'Extract Handwriting'}
        </button>
        <button
          onClick={handleCorrect}
          disabled={!result || loading || correcting}
          className="flex-1 py-2 border border-green-300 text-green-700 text-sm font-medium rounded-lg hover:bg-green-50 transition-colors disabled:opacity-50"
        >
          {correcting ? 'Correcting...' : 'Correct Text'}
        </button>
        <button
          onClick={handleSummarize}
          disabled={!selectedId || loading}
          className="flex-1 py-2 border border-primary-300 text-primary-700 text-sm font-medium rounded-lg hover:bg-primary-50 transition-colors disabled:opacity-50"
        >
          Summarize
        </button>
      </div>

      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}

      {result && (
        <div className="space-y-3">
          <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
            <p className="text-sm text-green-800 font-medium">✓ Handwriting extracted</p>
            <p className="text-xs text-green-700 mt-1">
              Found {result.blocks.length} block(s) using {result.engine_used}
            </p>
          </div>

          {/* Block list */}
          <div className="max-h-60 overflow-y-auto space-y-2">
            {result.blocks.map((block, i) => (
              <div key={block.id} className="border border-slate-200 rounded-lg p-3 bg-white">
                <div className="flex items-center gap-2 mb-1.5">
                  <span className="text-xs font-medium text-slate-400">Block {i + 1} · Page {block.page}</span>
                  {block.is_crossed_out && <span className="text-xs bg-red-50 text-red-600 px-1.5 py-0.5 rounded">Crossed out</span>}
                  <span className={`text-xs px-1.5 py-0.5 rounded ${
                    block.confidence > 0.8 ? 'bg-green-50 text-green-600' :
                    block.confidence > 0.5 ? 'bg-amber-50 text-amber-600' :
                    'bg-red-50 text-red-600'
                  }`}>
                    {Math.round(block.confidence * 100)}%
                  </span>
                  <span className="text-xs text-slate-400 capitalize">{block.style}</span>
                </div>
                <p className="text-sm text-slate-700">{block.text}</p>
                {block.corrected_text && block.corrected_text !== block.text && (
                  <div className="mt-1.5 pt-1.5 border-t border-slate-100">
                    <p className="text-xs text-green-600 font-medium">Corrected:</p>
                    <p className="text-sm text-green-700">{block.corrected_text}</p>
                  </div>
                )}
              </div>
            ))}
          </div>

          {result.total_text && (
            <div>
              <p className="text-xs font-medium text-slate-500 mb-1">Full extracted text:</p>
              <pre className="text-xs text-slate-700 bg-slate-50 rounded-lg p-3 border border-slate-200 whitespace-pre-wrap font-sans leading-relaxed max-h-40 overflow-y-auto">
                {result.total_text}
              </pre>
            </div>
          )}
        </div>
      )}

      {summaryResult && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg px-4 py-3 space-y-2">
          <p className="text-sm font-medium text-blue-800">
            📝 Summary ({summaryResult.word_count} words)
          </p>
          <p className="text-sm text-blue-700">{summaryResult.summary}</p>
          {summaryResult.key_points.length > 0 && (
            <div className="mt-2">
              <p className="text-xs font-medium text-blue-600 mb-1">Key points:</p>
              <ul className="list-disc list-inside text-xs text-blue-700 space-y-0.5">
                {summaryResult.key_points.map((point, i) => (
                  <li key={i}>{point}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}


// ── Smart Form Fill ─────────────────────────────────────────────────────────

function SmartFormFill({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [loading, setLoading] = useState(false);
  const [fields, setFields] = useState<Array<{ id: string; label: string; type: string; required: boolean }>>([]);
  const [detectResult, setDetectResult] = useState<{ is_form: boolean; field_count: number; detected_by: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [profiles, setProfiles] = useState<Array<{ id: string; name: string }>>([]);
  const [selectedProfile, setSelectedProfile] = useState('');
  const [fillResult, setFillResult] = useState<{ download_url: string; filled_count: number; total_fields: number } | null>(null);
  const [fillLoading, setFillLoading] = useState(false);

  const loadProfiles = async () => {
    try {
      const res = await api.listProfiles();
      setProfiles(res);
    } catch {}
  };

  useEffect(() => { loadProfiles(); }, []);

  const handleDetect = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setFields([]);
    setDetectResult(null);
    setFillResult(null);
    try {
      const res = await api.detectFormFields(selectedId);
      setFields(res.fields);
      setDetectResult({ is_form: res.is_form, field_count: res.field_count, detected_by: res.detected_by });
      // Initialize field values from detection
      const vals: Record<string, string> = {};
      res.fields.forEach((f) => { vals[f.label || f.name] = f.value || ''; });
      setFieldValues(vals);
    } catch (err) {
      setError((err as { message?: string })?.message || 'Detection failed');
    } finally {
      setLoading(false);
    }
  };

  const handleFill = async () => {
    if (!selectedId) return;
    setFillLoading(true);
    setError(null);
    try {
      const res = await api.autoFillForm({
        document_id: selectedId,
        profile_id: selectedProfile || undefined,
        field_values: fieldValues,
      });
      setFillResult({ download_url: res.download_url, filled_count: res.filled_count, total_fields: res.total_fields });

      // Trigger download
      if (res.download_url) {
        const token = localStorage.getItem('access_token');
        const dlResponse = await fetch(res.download_url, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (dlResponse.ok) {
          const blob = await dlResponse.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'filled_form.pdf';
          document.body.appendChild(a); a.click(); document.body.removeChild(a);
          URL.revokeObjectURL(url);
        }
      }
    } catch (err) {
      setError((err as { message?: string })?.message || 'Auto-fill failed');
    } finally {
      setFillLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <div className="flex gap-2">
          <select
            value={selectedId}
            onChange={(e) => { setSelectedId(e.target.value); setFields([]); setDetectResult(null); setFillResult(null); }}
            className="flex-1 border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="">Choose a document...</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <button onClick={handleDetect} disabled={!selectedId || loading}
            className="px-3 py-2 border border-slate-300 rounded-lg text-sm text-slate-700 hover:bg-slate-50 transition-colors disabled:opacity-50">
            Detect
          </button>
        </div>
      </div>

      {detectResult && (
        <div className={`px-3 py-2 rounded-lg text-sm ${detectResult.is_form ? 'bg-blue-50 text-blue-800 border border-blue-200' : 'bg-amber-50 text-amber-800 border border-amber-200'}`}>
          <div className="flex items-center gap-2">
            <span>{detectResult.is_form ? '📋' : '📄'}</span>
            <span className="font-medium">
              {detectResult.is_form ? `${detectResult.field_count} field(s) detected` : 'No form fields found'}
            </span>
            <span className="text-xs opacity-60 ml-auto">via {detectResult.detected_by}</span>
          </div>
        </div>
      )}

      {fields.length > 0 && (
        <div className="space-y-3">
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {fields.map((field, i) => (
              <div key={field.id || i} className="border border-slate-200 rounded-lg p-3 bg-white">
                <div className="flex items-center gap-2 mb-1.5">
                  <span className="text-xs font-medium text-slate-700">{field.label || `Field ${i + 1}`}</span>
                  <span className="text-xs px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 capitalize">{field.type}</span>
                  {field.required && <span className="text-xs text-red-500">*</span>}
                </div>
                <input
                  type="text"
                  value={fieldValues[field.label || field.name || ''] || ''}
                  onChange={(e) => setFieldValues((prev) => ({ ...prev, [field.label || field.name || '']: e.target.value }))}
                  placeholder={`Enter ${field.label || 'value'}...`}
                  className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
                />
              </div>
            ))}
          </div>

          {/* Profile selector */}
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Or auto-fill from profile</label>
            <select
              value={selectedProfile}
              onChange={(e) => setSelectedProfile(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <option value="">No profile selected</option>
              {profiles.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>

          <button onClick={handleFill} disabled={fillLoading}
            className="w-full py-2 bg-primary-600 text-white text-sm font-medium rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50">
            {fillLoading ? 'Filling...' : 'Fill Form'}
          </button>

          {fillResult && (
            <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
              <p className="text-sm text-green-800 font-medium">✓ Filled {fillResult.filled_count}/{fillResult.total_fields} fields</p>
              <p className="text-xs text-green-600 mt-1">Download started</p>
            </div>
          )}
        </div>
      )}

      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
    </div>
  );
}


// ── Profile Manager ─────────────────────────────────────────────────────────

function ProfileManager({ onClose }: { onClose: () => void }) {
  const [profiles, setProfiles] = useState<Array<{ id: string; name: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [fields, setFields] = useState<Array<{ key: string; value: string }>>([{ key: 'full_name', value: '' }, { key: 'email', value: '' }, { key: 'phone', value: '' }]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProfiles = async () => {
    setLoading(true);
    try {
      const res = await api.listProfiles();
      setProfiles(res);
    } catch {} finally { setLoading(false); }
  };

  useEffect(() => { loadProfiles(); }, []);

  const addField = () => setFields((prev) => [...prev, { key: '', value: '' }]);
  const removeField = (i: number) => setFields((prev) => prev.filter((_, idx) => idx !== i));
  const updateField = (i: number, k: string, v: string) => {
    setFields((prev) => prev.map((f, idx) => idx === i ? { ...f, [k]: v } : f));
  };

  const resetForm = () => {
    setName('');
    setFields([{ key: 'full_name', value: '' }, { key: 'email', value: '' }, { key: 'phone', value: '' }]);
    setEditId(null);
    setShowCreate(false);
  };

  const handleSave = async () => {
    if (!name.trim()) return;
    setSaving(true);
    setError(null);
    try {
      const profileData: Record<string, string> = {};
      fields.forEach((f) => { if (f.key.trim()) profileData[f.key.trim()] = f.value; });

      if (editId) {
        await api.updateProfile(editId, { name, profile_data: profileData });
      } else {
        await api.createProfile({ name, profile_data: profileData });
      }
      resetForm();
      await loadProfiles();
    } catch (err) {
      setError((err as { message?: string })?.message || 'Save failed');
    } finally { setSaving(false); }
  };

  const handleEdit = async (id: string) => {
    try {
      const profile = await api.getProfile(id);
      setName(profile.name);
      const fieldArray = Object.entries(profile.profile_data || {}).map(([key, value]) => ({ key, value }));
      setFields(fieldArray.length > 0 ? fieldArray : [{ key: '', value: '' }]);
      setEditId(id);
      setShowCreate(true);
    } catch {}
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteProfile(id);
      await loadProfiles();
    } catch {}
  };

  if (showCreate) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">{editId ? 'Edit Profile' : 'New Profile'}</h3>
          <button onClick={resetForm} className="text-xs text-slate-500 hover:text-slate-700">Cancel</button>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Profile Name</label>
          <input type="text" value={name} onChange={(e) => setName(e.target.value)}
            placeholder="e.g., My Info, Business Profile"
            className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-xs font-medium text-slate-700">Fields</label>
            <button onClick={addField} className="text-xs text-primary-600 hover:text-primary-700">+ Add field</button>
          </div>
          {fields.map((field, i) => (
            <div key={i} className="flex gap-2">
              <input type="text" value={field.key} onChange={(e) => updateField(i, 'key', e.target.value)}
                placeholder="Field name" className="flex-1 border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
              <input type="text" value={field.value} onChange={(e) => updateField(i, 'value', e.target.value)}
                placeholder="Value" className="flex-[2] border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
              <button onClick={() => removeField(i)} className="text-slate-400 hover:text-red-500 px-1">✕</button>
            </div>
          ))}
        </div>

        <button onClick={handleSave} disabled={saving || !name.trim()}
          className="w-full py-2 bg-primary-600 text-white text-sm font-medium rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50">
          {saving ? 'Saving...' : editId ? 'Update Profile' : 'Create Profile'}
        </button>

        {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-500">Save reusable form data for quick auto-fill</p>
        <button onClick={() => setShowCreate(true)}
          className="px-3 py-1.5 bg-primary-600 text-white text-xs font-medium rounded-lg hover:bg-primary-700 transition-colors">
          + New
        </button>
      </div>

      {loading ? (
        <div className="flex justify-center py-8"><Spinner size="sm" /></div>
      ) : profiles.length === 0 ? (
        <div className="text-center py-8">
          <div className="w-12 h-12 bg-slate-100 rounded-xl flex items-center justify-center mx-auto mb-3">
            <svg className="w-6 h-6 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
            </svg>
          </div>
          <p className="text-sm text-slate-500">No profiles yet</p>
          <p className="text-xs text-slate-400 mt-1">Create a profile to auto-fill forms</p>
        </div>
      ) : (
        <div className="space-y-2 max-h-80 overflow-y-auto">
          {profiles.map((p) => (
            <div key={p.id} className="flex items-center justify-between border border-slate-200 rounded-lg px-4 py-3 bg-white">
              <span className="text-sm font-medium text-slate-900">{p.name}</span>
              <div className="flex gap-1">
                <button onClick={() => handleEdit(p.id)} className="text-xs text-primary-600 hover:text-primary-700 px-2 py-1">Edit</button>
                <button onClick={() => handleDelete(p.id)} className="text-xs text-red-500 hover:text-red-600 px-2 py-1">Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}


// ── Docling Convert to Markdown ────────────────────────────────────────────

function DoclingForm({ documents, onClose }: { documents: Document[]; onClose: () => void }) {
  const [selectedId, setSelectedId] = useState('');
  const [format, setFormat] = useState<'markdown' | 'json' | 'html'>('markdown');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{
    markdown?: string;
    json?: Record<string, unknown>;
    html?: string;
    page_count?: number;
    filename?: string;
    metadata?: { title?: string; format?: string; pages?: number };
  } | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleConvert = async () => {
    if (!selectedId) return;
    setLoading(true);
    setError(null);
    setResult(null);
    setCopied(false);
    try {
      let res: any;
      if (format === 'json') {
        res = await api.convertToJson(selectedId);
      } else if (format === 'html') {
        res = await api.convertToHtml(selectedId);
      } else {
        res = await api.convertToMarkdown(selectedId);
      }
      setResult(res);
    } catch (err) {
      setError((err as { message?: string })?.message || 'Conversion failed');
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = async () => {
    let textToCopy = '';
    if (format === 'markdown') textToCopy = result?.markdown || '';
    else if (format === 'json') textToCopy = JSON.stringify(result?.json, null, 2);
    else textToCopy = result?.html || '';

    if (!textToCopy) return;
    try {
      await navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {}
  };

  const handleDownload = () => {
    let textToDownload = '';
    let ext = '.md';
    let mime = 'text/markdown';

    if (format === 'markdown') {
      textToDownload = result?.markdown || '';
      ext = '.md';
      mime = 'text/markdown';
    } else if (format === 'json') {
      textToDownload = JSON.stringify(result?.json, null, 2);
      ext = '.json';
      mime = 'application/json';
    } else {
      textToDownload = result?.html || '';
      ext = '.html';
      mime = 'text/html';
    }

    if (!textToDownload) return;
    const blob = new Blob([textToDownload], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const filename = result?.filename?.replace(/\.[^.]+$/, '') || 'document';
    a.href = url;
    a.download = `${filename}${ext}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const displayContent = () => {
    if (format === 'markdown') return result?.markdown || '';
    if (format === 'json') return JSON.stringify(result?.json, null, 2);
    return result?.html || '';
  };

  return (
    <div className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">Select Document</label>
        <select
          value={selectedId}
          onChange={(e) => { setSelectedId(e.target.value); setResult(null); setError(null); }}
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        >
          <option value="">Choose a document...</option>
          {documents.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
      </div>

      {/* Format selector */}
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1.5">Output Format</label>
        <div className="grid grid-cols-3 gap-2">
          {[
            { id: 'markdown' as const, label: 'Markdown', desc: 'LLM-ready text with tables' },
            { id: 'json' as const, label: 'JSON', desc: 'Structured data (lossless)' },
            { id: 'html' as const, label: 'HTML', desc: 'Preserved document layout' },
          ].map((opt) => (
            <button
              key={opt.id}
              onClick={() => { setFormat(opt.id); setResult(null); }}
              className={`flex flex-col items-center gap-1 border rounded-lg px-3 py-2.5 transition-colors ${
                format === opt.id
                  ? 'border-primary-500 bg-primary-50 text-primary-700'
                  : 'border-slate-300 text-slate-600 hover:bg-slate-50'
              }`}
            >
              <span className="text-xs font-semibold">{opt.label}</span>
              <span className="text-[10px] text-center leading-tight opacity-70">{opt.desc}</span>
            </button>
          ))}
        </div>
      </div>

      <Button onClick={handleConvert} disabled={!selectedId || loading} loading={loading} className="w-full">
        {loading ? 'Converting...' : `Convert to ${format === 'markdown' ? 'Markdown' : format === 'json' ? 'JSON' : 'HTML'}`}
      </Button>

      {error && <p className="text-sm text-red-600 bg-red-50 px-3 py-2 rounded-lg">{error}</p>}

      {result && (
        <div className="space-y-3">
          {/* Success banner + metadata */}
          <div className="bg-green-50 border border-green-200 rounded-lg px-4 py-3">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-green-800 font-medium">✓ Converted successfully</p>
                <p className="text-xs text-green-700 mt-0.5">
                  {result.filename}
                  {result.page_count ? ` · ${result.page_count} page(s)` : ''}
                  {result.metadata?.title ? ` · ${result.metadata.title}` : ''}
                </p>
              </div>
              <div className="flex gap-1.5">
                {/* Copy button */}
                <button
                  onClick={handleCopy}
                  className="px-2.5 py-1.5 text-xs font-medium rounded-lg border border-green-300 text-green-700 hover:bg-green-100 transition-colors flex items-center gap-1"
                >
                  {copied ? (
                    <><svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>Copied!</>
                  ) : (
                    <><svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>Copy</>
                  )}
                </button>
                {/* Download button */}
                <button
                  onClick={handleDownload}
                  className="px-2.5 py-1.5 text-xs font-medium rounded-lg border border-primary-300 text-primary-700 hover:bg-primary-50 transition-colors flex items-center gap-1"
                >
                  <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  </svg>
                  Download
                </button>
              </div>
            </div>
          </div>

          {/* Content preview */}
          <div className="border border-slate-200 rounded-lg overflow-hidden">
            <div className="flex items-center justify-between px-4 py-2 bg-slate-50 border-b border-slate-200">
              <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                {format === 'markdown' ? 'Markdown Output' : format === 'json' ? 'JSON Output' : 'HTML Output'}
              </span>
              <span className="text-[10px] text-slate-400">
                {format === 'markdown'
                  ? `${result.markdown?.length || 0} chars`
                  : format === 'json'
                  ? `${JSON.stringify(result.json ?? '').length} chars`
                  : `${result.html?.length || 0} chars`}
              </span>
            </div>
            <pre className="max-h-72 overflow-y-auto p-4 bg-white text-xs text-slate-700 font-mono leading-relaxed whitespace-pre-wrap">
              {displayContent() || '(No content generated)'}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}


// ── Main Page ──────────────────────────────────────────────────────────────

export default function ToolsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [activeTool, setActiveTool] = useState<ToolId | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadDocs() {
      try {
        const docs = await api.listDocuments() as unknown as Document[];
        setDocuments(docs);
      } catch {
        // Ignore
      } finally {
        setLoading(false);
      }
    }
    loadDocs();
  }, []);

  const router = useRouter();

  const handleToolClick = (toolId: ToolId) => {
    // Image editor opens as its own page
    if (toolId === 'image-editor') {
      router.push('/dashboard/tools/image-editor');
      return;
    }
    if (toolId === 'watermark') {
      router.push('/dashboard/tools/watermark');
      return;
    }
    setActiveTool(toolId);
  };

  const renderForm = () => {
    if (!activeTool) return null;
    // Filter documents: PDF-specific tools show only PDFs
    const pdfTools: ToolId[] = ['compress', 'merge', 'split', 'rotate', 'delete-pages', 'pdf-to-image'];
    const filteredDocs = pdfTools.includes(activeTool)
      ? documents.filter((d) => !d.document_type || d.document_type === 'digital' || d.document_type === 'scanned')
      : documents;
    const shared = { documents: filteredDocs, onClose: () => setActiveTool(null) };
    const toolTitle = tools.find((t) => t.id === activeTool)?.title || '';

    const forms: Record<ToolId, React.ReactNode> = {
      compress: <CompressForm {...shared} />,
      merge: <MergeForm {...shared} />,
      split: <SplitForm {...shared} />,
      rotate: <RotateForm {...shared} />,
      'delete-pages': <DeletePagesForm {...shared} />,
      'pdf-to-image': <PdfToImageForm {...shared} />,
      'image-to-pdf': <ImageToPdfForm onClose={() => setActiveTool(null)} />,
      'ocr': <OcrForm documents={filteredDocs} onClose={() => setActiveTool(null)} />,
      'handwriting': <HandwritingForm documents={filteredDocs} onClose={() => setActiveTool(null)} />,
      'forms': <SmartFormFill documents={filteredDocs} onClose={() => setActiveTool(null)} />,
      'profiles': <ProfileManager onClose={() => setActiveTool(null)} />,
      'docling': <DoclingForm documents={filteredDocs} onClose={() => setActiveTool(null)} />,
    };

    return (
      <Modal open={!!activeTool} onClose={() => setActiveTool(null)} title={toolTitle}>
        {forms[activeTool]}
      </Modal>
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">PDF Tools</h1>
        <p className="text-sm text-slate-500 mt-1">Powerful utilities for your documents</p>
      </div>

      {loading ? (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tools.map((tool) => (
            <Card key={tool.id} hover className="cursor-pointer" onClick={() => handleToolClick(tool.id)}>
              <div className="space-y-3">
                <div className="w-10 h-10 bg-primary-50 rounded-lg flex items-center justify-center text-primary-600">
                  {tool.icon}
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900">{tool.title}</h3>
                  <p className="text-sm text-slate-500 mt-1">{tool.description}</p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {renderForm()}
    </div>
  );
}
