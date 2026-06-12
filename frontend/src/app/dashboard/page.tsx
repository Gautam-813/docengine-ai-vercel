'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import Link from 'next/link';
import { api } from '@/services/api';
import { Card, Button, EmptyState } from '@/components/ui';

interface Document {
  id: string;
  name: string;
  created_at: string;
  file_size?: number;
  page_count?: number;
  document_type?: string;
  status: string;
  thumbnail_url?: string;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchDocuments = useCallback(async () => {
    try {
      const docs = await api.listDocuments() as unknown as Document[];
      setDocuments(docs);
    } catch (err) {
      console.error('Failed to load documents:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadProgress(`Uploading ${file.name}...`);

    try {
      const result = await api.uploadDocument(file);
      setUploadProgress(
        result.document_type
          ? `✅ ${file.name} uploaded (${result.document_type})`
          : `✅ ${file.name} uploaded`
      );

      // Refresh document list
      await fetchDocuments();
    } catch (err) {
      const error = err as { message?: string };
      setUploadProgress(`❌ Upload failed: ${error?.message || 'Unknown error'}`);
    } finally {
      setUploading(false);
      // Clear the file input so the same file can be re-selected
      if (fileInputRef.current) fileInputRef.current.value = '';
      setTimeout(() => setUploadProgress(null), 3000);
    }
  };

  const handleDelete = async (docId: string, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();

    if (!confirm('Delete this document?')) return;

    try {
      await api.deleteDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      console.error('Failed to delete document:', err);
    }
  };

  const filtered = documents.filter((doc) =>
    doc.name.toLowerCase().includes(search.toLowerCase())
  );

  const formatFileSize = (bytes?: number) => {
    if (!bytes) return '';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const getTypeBadge = (type?: string) => {
    switch (type) {
      case 'digital':
        return <span className="text-xs px-1.5 py-0.5 bg-green-50 text-green-700 rounded font-medium">PDF</span>;
      case 'scanned':
        return <span className="text-xs px-1.5 py-0.5 bg-amber-50 text-amber-700 rounded font-medium">Scanned</span>;
      case 'image':
        return <span className="text-xs px-1.5 py-0.5 bg-purple-50 text-purple-700 rounded font-medium">Image</span>;
      default:
        return null;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Documents</h1>
          <p className="text-sm text-slate-500 mt-1">
            {loading ? 'Loading...' : `${documents.length} document${documents.length !== 1 ? 's' : ''}`}
          </p>
        </div>
        <div className="relative">
          <Button onClick={() => fileInputRef.current?.click()} loading={uploading}>
            <svg className="w-4 h-4 mr-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            Upload Document
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.tiff"
            className="hidden"
            onChange={handleFileUpload}
            disabled={uploading}
          />
        </div>
      </div>

      {/* Upload progress */}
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

      {/* Search */}
      <div className="relative max-w-md">
        <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
        <input
          type="text"
          placeholder="Search documents..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-10 pr-4 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
        />
      </div>

      {/* Document grid or empty state */}
      {loading ? (
        <div className="flex items-center justify-center py-20">
          <div className="animate-spin w-8 h-8 border-4 border-primary-200 border-t-primary-600 rounded-full" />
        </div>
      ) : filtered.length === 0 ? (
        <Card>
          <EmptyState
            icon={
              <svg className="w-16 h-16" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 13h6m-3-3v6m5 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
            }
            title={search ? 'No documents match your search' : 'No documents yet'}
            description={
              search
                ? 'Try a different search term'
                : 'Upload your first PDF, image, or scanned document to get started.'
            }
            action={
              !search ? (
                <Button onClick={() => fileInputRef.current?.click()}>
                  Upload Your First Document
                </Button>
              ) : undefined
            }
          />
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((doc) => (
            <Link key={doc.id} href={`/workspace/${doc.id}`}>
              <Card hover className="h-full cursor-pointer relative group">
                {/* Thumbnail or icon */}
                <div className="flex items-start gap-3">
                  <div className={`w-12 h-14 rounded flex items-center justify-center flex-shrink-0 overflow-hidden ${
                    doc.thumbnail_url ? '' : 'bg-red-50'
                  }`}>
                    {doc.thumbnail_url ? (
                      <img
                        src={doc.thumbnail_url}
                        alt={doc.name}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <svg className="w-6 h-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                      </svg>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <p className="font-medium text-slate-900 truncate">{doc.name}</p>
                      {getTypeBadge(doc.document_type)}
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {new Date(doc.created_at).toLocaleDateString()}
                      {doc.page_count ? ` · ${doc.page_count} page${doc.page_count !== 1 ? 's' : ''}` : ''}
                      {doc.file_size ? ` · ${formatFileSize(doc.file_size)}` : ''}
                    </p>
                  </div>

                  {/* Delete button */}
                  <button
                    onClick={(e) => handleDelete(doc.id, e)}
                    className="absolute top-2 right-2 p-1.5 rounded-lg text-slate-300 hover:text-red-500 hover:bg-red-50 opacity-0 group-hover:opacity-100 transition-all"
                    title="Delete document"
                  >
                    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                  </button>
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
