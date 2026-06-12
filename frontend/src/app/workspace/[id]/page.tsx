'use client';

import { useState, useEffect, useCallback } from 'react';
import { useParams, notFound } from 'next/navigation';
import { WorkspaceLayout } from '@/components/layouts/WorkspaceLayout';
import { RouteGuard } from '@/components/RouteGuard';
import { PdfViewer } from '@/components/features/PdfViewer';
import { PageThumbnails } from '@/components/features/PageThumbnails';
import { EditorToolbar } from '@/components/features/editor/EditorToolbar';
import { EditorLayers } from '@/components/features/editor/EditorLayers';
import { FindReplacePanel } from '@/components/features/editor/FindReplacePanel';
import { SignaturePlacement } from '@/components/features/editor/SignaturePlacement';
import { ImageInsert } from '@/components/features/editor/ImageInsert';
import { LinkEditor } from '@/components/features/editor/LinkEditor';
import { AiAssistantPanel } from '@/components/features/AiAssistantPanel';
import { EditorProvider, useEditor } from '@/contexts/EditorContext';
import { Spinner } from '@/components/ui';
import { api } from '@/services/api';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

interface DocumentDetail {
  id: string;
  name: string;
  pages: number;
  status: string;
  file_size: number;
  document_type: string;
  width: number;
  height: number;
  has_text: boolean;
  created_at: string;
  updated_at: string;
}

function WorkspaceInner({
  documentId,
  document,
  pdfUrl,
  loading,
  error,
  currentPage,
  setCurrentPage,
  showThumbnails,
  setShowThumbnails,
  rightPanel,
}: {
  documentId: string;
  document: DocumentDetail | null;
  pdfUrl: string | null;
  loading: boolean;
  error: string | null;
  currentPage: number;
  setCurrentPage: (page: number) => void;
  showThumbnails: boolean;
  setShowThumbnails: (show: boolean) => void;
  rightPanel: React.ReactNode;
}) {
  const { shapes, pendingEdits, clearPendingEdits } = useEditor();
  const [exporting, setExporting] = useState(false);
  const [exportResult, setExportResult] = useState<{ download_url: string; version: number } | null>(null);

  const handleExport = useCallback(async () => {
    if (!documentId) return;
    setExporting(true);
    setExportResult(null);
    try {
      // First, apply any pending text edits to the backend
      if (pendingEdits.length > 0) {
        await api.applyTextEdits(documentId, pendingEdits as Parameters<typeof api.applyTextEdits>[1]);
        clearPendingEdits();
      }

      // Then export with overlay shapes
      const res = await api.exportPdf({
        document_id: documentId,
        shapes: shapes.map((s) => ({
          id: s.id,
          type: s.type,
          pageNumber: s.pageNumber,
          data: s.data,
          createdAt: s.createdAt,
        })),
      });
      setExportResult({ download_url: res.download_url, version: res.version_number });

      // Trigger download
      const token = localStorage.getItem('access_token');
      const dlResponse = await fetch(res.download_url, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (dlResponse.ok) {
        const blob = await dlResponse.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${document?.name || 'document'}_export.pdf`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }
    } catch (err) {
      console.error('Export failed:', err);
      alert('Export failed. Please try again.');
    } finally {
      setExporting(false);
    }
  }, [documentId, shapes, pendingEdits, clearPendingEdits, document?.name]);

  return (
    <>
      <WorkspaceLayout
        documentName={document?.name || `Document ${documentId.slice(0, 8)}...`}
        rightPanel={rightPanel}
        onExport={handleExport}
        exporting={exporting}
      >
        <EditorToolbar />
        <FindReplacePanel documentId={documentId} />
        <SignaturePlacement documentId={documentId} />
        <ImageInsert documentId={documentId} />
        <LinkEditor documentId={documentId} />

        {loading ? (
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-8 min-h-[600px] w-full max-w-4xl flex items-center justify-center">
            <div className="text-center">
              <Spinner size="lg" />
              <p className="text-sm text-slate-500 mt-4">Loading document...</p>
            </div>
          </div>
        ) : error ? (
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-8 min-h-[600px] w-full max-w-4xl flex items-center justify-center">
            <div className="text-center">
              <div className="w-16 h-16 bg-red-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
                <svg className="w-8 h-8 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
                </svg>
              </div>
              <p className="text-slate-700 font-medium mb-1">Failed to load document</p>
              <p className="text-sm text-slate-500 max-w-md">{error}</p>
            </div>
          </div>
        ) : pdfUrl ? (
          <div className="flex w-full h-full gap-0">
            {showThumbnails && (
              <div className="w-48 flex-shrink-0">
                <PageThumbnails
                  key={documentId}
                  fileUrl={pdfUrl}
                  numPages={document?.pages || 1}
                  currentPage={currentPage}
                  onPageClick={setCurrentPage}
                />
              </div>
            )}
            <div className="flex-1 min-w-0">
              <PdfViewer
                key={documentId}
                fileUrl={pdfUrl}
                fileName={document?.name}
                documentId={documentId}
                pageNumber={currentPage}
                onPageChange={setCurrentPage}
                showThumbnails={showThumbnails}
                onToggleThumbnails={() => setShowThumbnails((prev) => !prev)}
              />
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-8 min-h-[600px] w-full max-w-4xl flex items-center justify-center">
            <div className="text-center">
              <div className="w-16 h-16 bg-slate-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
                <svg className="w-8 h-8 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                </svg>
              </div>
              <p className="text-slate-500 text-sm">No document URL available</p>
            </div>
          </div>
        )}

        {exportResult && (
          <div className="fixed bottom-6 right-6 bg-white border border-green-200 rounded-xl shadow-lg px-5 py-4 z-50 max-w-sm">
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 bg-green-50 rounded-lg flex items-center justify-center flex-shrink-0">
                <svg className="w-4 h-4 text-green-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              </div>
              <div>
                <p className="text-sm font-medium text-slate-900">Exported successfully</p>
                <p className="text-xs text-slate-500 mt-0.5">Version {exportResult.version} — Download started</p>
                <button onClick={() => setExportResult(null)} className="text-xs text-primary-600 hover:text-primary-700 mt-1 font-medium">
                  Dismiss
                </button>
              </div>
            </div>
          </div>
        )}
      </WorkspaceLayout>
    </>
  );
}

export default function WorkspacePage() {
  const params = useParams();
  const documentId = params?.id as string;

  const [document, setDocument] = useState<DocumentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [showThumbnails, setShowThumbnails] = useState(true);

  if (!documentId) return notFound();

  useEffect(() => {
    let cancelled = false;

    async function loadDocument() {
      try {
        const doc = await api.getDocument(documentId) as unknown as DocumentDetail;
        if (cancelled) return;
        setDocument(doc);

        const token = localStorage.getItem('access_token');
        const response = await fetch(`${API_BASE}/documents/${documentId}/download`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });

        if (!response.ok) throw new Error('Failed to fetch PDF file');

        const blob = await response.blob();
        if (cancelled) return;

        const objectUrl = URL.createObjectURL(blob);
        setPdfUrl(objectUrl);
      } catch (err) {
        if (cancelled) return;
        setError((err as { message?: string })?.message || 'Failed to load document');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadDocument();
    return () => { cancelled = true; };
  }, [documentId]);

  useEffect(() => {
    return () => {
      if (pdfUrl && pdfUrl.startsWith('blob:')) {
        URL.revokeObjectURL(pdfUrl);
      }
    };
  }, [pdfUrl]);

  const rightPanel = (
    <div className="h-full flex flex-col">
      <AiAssistantPanel
        documentId={documentId}
        onApplyOperations={(operations) => {
          console.log('AI generated operations:', operations);
        }}
      />
      <EditorLayers />
    </div>
  );

  return (
    <RouteGuard>
      <EditorProvider>
        <WorkspaceInner
          documentId={documentId}
          document={document}
          pdfUrl={pdfUrl}
          loading={loading}
          error={error}
          currentPage={currentPage}
          setCurrentPage={setCurrentPage}
          showThumbnails={showThumbnails}
          setShowThumbnails={setShowThumbnails}
          rightPanel={rightPanel}
        />
      </EditorProvider>
    </RouteGuard>
  );
}
