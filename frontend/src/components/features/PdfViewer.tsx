'use client';

import { useState, useCallback, useEffect, useRef } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/TextLayer.css';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import { EditorCanvas } from '@/components/features/editor/EditorCanvas';
import { InlineTextLayer } from '@/components/features/editor/InlineTextLayer';
import { useEditor } from '@/contexts/EditorContext';
import { api } from '@/services/api';

pdfjs.GlobalWorkerOptions.workerSrc = `https://unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

interface PdfViewerProps {
  fileUrl: string;
  fileName?: string;
  documentId?: string;
  pageNumber: number;
  onPageChange: (page: number) => void;
  showThumbnails?: boolean;
  onToggleThumbnails?: () => void;
}

type FitMode = 'page' | 'width';

export function PdfViewer({
  fileUrl,
  fileName,
  documentId,
  pageNumber,
  onPageChange,
  showThumbnails,
  onToggleThumbnails,
}: PdfViewerProps) {
  const [numPages, setNumPages] = useState<number>(0);
  const [scale, setScale] = useState(1);
  const [fitMode, setFitMode] = useState<FitMode>('width');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showPageInput, setShowPageInput] = useState(false);
  const [pageInputValue, setPageInputValue] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);
  const pageContainerRef = useRef<HTMLDivElement>(null);
  const pageInputRef = useRef<HTMLInputElement>(null);
  const { editingEnabled, layerVisibility, setPdfTextBlocks, activeTool } = useEditor();
  const [pageDimensions, setPageDimensions] = useState({ width: 0, height: 0 });
  const [textExtracted, setTextExtracted] = useState(false);

  const updateScale = useCallback(
    (width: number, height: number) => {
      if (!containerRef.current) return;
      const containerWidth = containerRef.current.clientWidth - 64;
      const containerHeight = containerRef.current.clientHeight - 64;

      if (fitMode === 'width') {
        setScale(Math.max(0.25, Math.min(3, containerWidth / width)));
      } else {
        const scaleW = containerWidth / width;
        const scaleH = containerHeight / height;
        setScale(Math.max(0.25, Math.min(3, Math.min(scaleW, scaleH))));
      }
    },
    [fitMode]
  );

  const onDocumentLoadSuccess = useCallback(({ numPages: pages }: { numPages: number }) => {
    setNumPages(pages);
    setLoading(false);
    setError(null);
    setTextExtracted(false);
  }, []);

  const onDocumentLoadError = useCallback((err: Error) => {
    console.error('PDF load error:', err);
    setLoading(false);
    setError(err.message || 'Failed to load PDF');
  }, []);

  const onPageLoadSuccess = useCallback(
    (page: { width: number; height: number }) => {
      setPageDimensions({ width: page.width, height: page.height });
      updateScale(page.width, page.height);
    },
    [updateScale]
  );

  // Extract text blocks when page changes and editing is enabled
  useEffect(() => {
    if (!editingEnabled || !documentId || !pageDimensions.width) return;

    let cancelled = false;

    async function extractText() {
      try {
        const data = await api.extractTextBlocks(documentId!, pageNumber);
        if (!cancelled) {
          setPdfTextBlocks(data.pages || []);
          setTextExtracted(true);
        }
      } catch (err) {
        console.warn('Could not extract text blocks:', err);
      }
    }

    extractText();
    return () => {
      cancelled = true;
    };
  }, [editingEnabled, documentId, pageNumber, pageDimensions.width, setPdfTextBlocks]);

  const zoomIn = useCallback(() => {
    setFitMode('page');
    setScale((prev) => Math.min(3, prev + 0.25));
  }, []);

  const zoomOut = useCallback(() => {
    setFitMode('page');
    setScale((prev) => Math.max(0.25, prev - 0.25));
  }, []);

  const goToPrevPage = useCallback(() => {
    onPageChange(Math.max(1, pageNumber - 1));
  }, [pageNumber, onPageChange]);

  const goToNextPage = useCallback(() => {
    onPageChange(Math.min(numPages, pageNumber + 1));
  }, [numPages, pageNumber, onPageChange]);

  const goToFirstPage = useCallback(() => onPageChange(1), [onPageChange]);
  const goToLastPage = useCallback(() => onPageChange(numPages), [numPages, onPageChange]);

  const handlePageInputSubmit = useCallback(() => {
    const page = parseInt(pageInputValue, 10);
    if (page >= 1 && page <= numPages) {
      onPageChange(page);
    }
    setShowPageInput(false);
    setPageInputValue('');
  }, [pageInputValue, numPages, onPageChange]);

  const handleFitWidth = useCallback(() => setFitMode('width'), []);
  const handleFitPage = useCallback(() => setFitMode('page'), []);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;

      switch (e.key) {
        case 'ArrowLeft':
        case 'PageUp':
          goToPrevPage();
          break;
        case 'ArrowRight':
        case 'PageDown':
          goToNextPage();
          break;
        case 'Home':
          goToFirstPage();
          break;
        case 'End':
          goToLastPage();
          break;
        case '+':
          zoomIn();
          break;
        case '-':
          zoomOut();
          break;
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [goToPrevPage, goToNextPage, goToFirstPage, goToLastPage, zoomIn, zoomOut]);

  useEffect(() => {
    if (showPageInput && pageInputRef.current) {
      pageInputRef.current.focus();
      pageInputRef.current.select();
    }
  }, [showPageInput]);

  const zoomPercent = Math.round(scale * 100);

  // Determine if we should show the inline text layer
  const showInlineText =
    editingEnabled &&
    textExtracted &&
    (activeTool === 'select' || activeTool === 'text' || activeTool === 'whiteout' || activeTool === 'strikeout' || activeTool === 'underline' || activeTool === 'highlight-annot');

  return (
    <div className="h-full flex flex-col bg-slate-100 rounded-xl overflow-hidden border border-slate-200">
      {/* Toolbar */}
      <div className="bg-white border-b border-slate-200 px-4 py-2 flex items-center gap-1 flex-shrink-0">
        <button onClick={goToFirstPage} disabled={pageNumber <= 1} className="p-1.5 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors" title="First page (Home)">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 19l-7-7 7-7m8 14l-7-7 7-7" /></svg>
        </button>
        <button onClick={goToPrevPage} disabled={pageNumber <= 1} className="p-1.5 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors" title="Previous page">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" /></svg>
        </button>

        <div className="flex items-center gap-1 mx-2 min-w-[100px] justify-center">
          {showPageInput ? (
            <div className="flex items-center gap-1">
              <input ref={pageInputRef} type="number" min={1} max={numPages} value={pageInputValue} onChange={(e) => setPageInputValue(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') handlePageInputSubmit(); if (e.key === 'Escape') setShowPageInput(false); }} onBlur={handlePageInputSubmit} className="w-14 px-1.5 py-0.5 text-sm border border-slate-300 rounded text-center focus:outline-none focus:ring-1 focus:ring-primary-500" />
              <span className="text-sm text-slate-500">/ {numPages}</span>
            </div>
          ) : (
            <button onClick={() => { setPageInputValue(String(pageNumber)); setShowPageInput(true); }} className="text-sm text-slate-700 hover:text-primary-600 font-medium px-2 py-0.5 rounded hover:bg-slate-100 transition-colors">
              {pageNumber} / {numPages}
            </button>
          )}
        </div>

        <button onClick={goToNextPage} disabled={pageNumber >= numPages} className="p-1.5 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors" title="Next page">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" /></svg>
        </button>
        <button onClick={goToLastPage} disabled={pageNumber >= numPages} className="p-1.5 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors" title="Last page">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 5l7 7-7 7M5 5l7 7-7 7" /></svg>
        </button>

        <div className="w-px h-6 bg-slate-200 mx-2" />

        <button onClick={zoomOut} disabled={scale <= 0.25} className="p-1.5 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors" title="Zoom out">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 12H4" /></svg>
        </button>
        <span className="text-sm text-slate-600 font-medium w-12 text-center tabular-nums">{zoomPercent}%</span>
        <button onClick={zoomIn} disabled={scale >= 3} className="p-1.5 rounded hover:bg-slate-100 text-slate-500 hover:text-slate-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors" title="Zoom in">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" /></svg>
        </button>

        <div className="w-px h-6 bg-slate-200 mx-2" />

        {onToggleThumbnails && (
          <button onClick={onToggleThumbnails} className={`p-1.5 rounded transition-colors ${showThumbnails ? 'bg-primary-50 text-primary-600' : 'hover:bg-slate-100 text-slate-500 hover:text-slate-700'}`} title={showThumbnails ? 'Hide thumbnails' : 'Show thumbnails'}>
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h2M4 12h2M4 18h2M9 6h11M9 12h11M9 18h11" /></svg>
          </button>
        )}

        <div className="w-px h-6 bg-slate-200 mx-2" />

        <button onClick={handleFitWidth} className={`p-1.5 rounded transition-colors ${fitMode === 'width' ? 'bg-primary-50 text-primary-600' : 'hover:bg-slate-100 text-slate-500 hover:text-slate-700'}`} title="Fit to width">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" /></svg>
        </button>
        <button onClick={handleFitPage} className={`p-1.5 rounded transition-colors ${fitMode === 'page' ? 'bg-primary-50 text-primary-600' : 'hover:bg-slate-100 text-slate-500 hover:text-slate-700'}`} title="Fit to page">
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zm10 0a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zm10 0a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" /></svg>
        </button>
      </div>

      {/* Document area */}
      <div ref={containerRef} className="flex-1 overflow-auto flex items-start justify-center p-8">
        {error ? (
          <div className="flex flex-col items-center justify-center py-20 text-center">
            <div className="w-16 h-16 bg-red-50 rounded-2xl flex items-center justify-center mb-4">
              <svg className="w-8 h-8 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" /></svg>
            </div>
            <p className="text-slate-700 font-medium mb-1">Failed to load document</p>
            <p className="text-sm text-slate-500 max-w-md">{error}</p>
          </div>
        ) : loading ? (
          <div className="flex flex-col items-center justify-center py-20">
            <div className="animate-spin w-10 h-10 border-4 border-primary-200 border-t-primary-600 rounded-full mb-4" />
            <p className="text-sm text-slate-500">Loading document...</p>
            {fileName && <p className="text-xs text-slate-400 mt-1">{fileName}</p>}
          </div>
        ) : (
          <Document file={fileUrl} onLoadSuccess={onDocumentLoadSuccess} onLoadError={onDocumentLoadError} className="pdf-document">
            <div ref={pageContainerRef} className="relative" style={{ display: 'inline-block' }}>
              <Page
                pageNumber={pageNumber}
                scale={scale}
                onLoadSuccess={onPageLoadSuccess}
                renderTextLayer
                renderAnnotationLayer
                className="pdf-page"
              />

              {/* Inline text editing layer */}
              {showInlineText && documentId && (
                <InlineTextLayer
                  pageNumber={pageNumber}
                  pageWidth={pageDimensions.width * scale}
                  pageHeight={pageDimensions.height * scale}
                  documentId={documentId}
                />
              )}

              {/* Konva editor canvas overlay */}
              {editingEnabled && pageDimensions.width > 0 && !showInlineText && (
                <EditorCanvas
                  pageNumber={pageNumber}
                  pageWidth={pageDimensions.width * scale}
                  pageHeight={pageDimensions.height * scale}
                  containerRef={pageContainerRef}
                />
              )}
            </div>
          </Document>
        )}
      </div>

      {/* Bottom status bar */}
      <div className="bg-white border-t border-slate-200 px-4 py-1.5 flex items-center gap-3 text-xs text-slate-400 flex-shrink-0">
        {numPages > 0 && (
          <>
            <span>Page {pageNumber} of {numPages}</span>
            <span className="text-slate-300">·</span>
            <span>{zoomPercent}% zoom</span>
            <span className="text-slate-300">·</span>
            <span>Fit to {fitMode === 'width' ? 'width' : 'page'}</span>
          </>
        )}
        <div className="flex-1" />
        <span className="text-slate-300">
          ← → navigate · +/- zoom · Home/End jump
        </span>
      </div>
    </div>
  );
}
