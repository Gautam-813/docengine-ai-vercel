'use client';

import { useState, useCallback } from 'react';
import { useEditor } from '@/contexts/EditorContext';
import { api } from '@/services/api';

interface LinkEditorProps {
  documentId: string;
}

type LinkType = 'web' | 'email' | 'phone' | 'page';

export function LinkEditor({ documentId }: LinkEditorProps) {
  const { activeTool, setActiveTool, pageNumber } = useEditor();
  const [showDialog, setShowDialog] = useState(false);
  const [linkType, setLinkType] = useState<LinkType>('web');
  const [url, setUrl] = useState('');
  const [title, setTitle] = useState('');
  const [targetPage, setTargetPage] = useState('1');
  const [loading, setLoading] = useState(false);
  const [linkArea, setLinkArea] = useState<{ x: number; y: number; width: number; height: number } | null>(null);
  const [isSelecting, setIsSelecting] = useState(false);
  const [startPos, setStartPos] = useState<{ x: number; y: number } | null>(null);

  const handleSelectArea = useCallback(() => {
    setIsSelecting(true);
    setLinkArea(null);
  }, []);

  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    if (!isSelecting) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setStartPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
  }, [isSelecting]);

  const handleMouseUp = useCallback((e: React.MouseEvent) => {
    if (!isSelecting || !startPos) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const endX = e.clientX - rect.left;
    const endY = e.clientY - rect.top;

    const x = Math.min(startPos.x, endX);
    const y = Math.min(startPos.y, endY);
    const width = Math.abs(endX - startPos.x);
    const height = Math.abs(endY - startPos.y);

    if (width > 10 && height > 10) {
      setLinkArea({ x, y, width, height });
      setShowDialog(true);
    }

    setIsSelecting(false);
    setStartPos(null);
  }, [isSelecting, startPos]);

  const handleSaveLink = useCallback(async () => {
    if (!linkArea) return;

    setLoading(true);
    try {
      const finalUrl = linkType === 'page' ? targetPage : url;

      await api.addLink(documentId, {
        page_number: pageNumber,
        x: linkArea.x,
        y: linkArea.y,
        width: linkArea.width,
        height: linkArea.height,
        link_type: linkType,
        url: finalUrl,
        title,
      });

      setShowDialog(false);
      setLinkArea(null);
      setUrl('');
      setTitle('');
      setActiveTool('select');
    } catch (err) {
      console.error('Failed to add link:', err);
      alert('Failed to add link. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [documentId, pageNumber, linkArea, linkType, url, title, targetPage, setActiveTool]);

  const handleCancel = useCallback(() => {
    setShowDialog(false);
    setLinkArea(null);
    setUrl('');
    setTitle('');
  }, []);

  if (activeTool !== 'link') return null;

  return (
    <>
      {/* Selection overlay */}
      {isSelecting && (
        <div
          className="absolute inset-0 z-40 cursor-crosshair"
          onMouseDown={handleMouseDown}
          onMouseUp={handleMouseUp}
        >
          <div className="absolute top-4 left-1/2 -translate-x-1/2 bg-black/80 text-white text-xs px-3 py-1.5 rounded-full">
            Click and drag to create a link area
          </div>
          {linkArea && (
            <div
              className="absolute border-2 border-dashed border-primary-500 bg-primary-100/30"
              style={{
                left: linkArea.x,
                top: linkArea.y,
                width: linkArea.width,
                height: linkArea.height,
              }}
            />
          )}
        </div>
      )}

      {/* Link dialog */}
      {showDialog && linkArea && (
        <div className="absolute top-20 left-1/2 -translate-x-1/2 bg-white rounded-xl shadow-lg border border-slate-200 p-4 z-50 w-96">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Add Link</h3>
            <button onClick={handleCancel} className="p-1 text-slate-400 hover:text-slate-600">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          {/* Link type tabs */}
          <div className="flex gap-1 mb-3 bg-slate-100 rounded-lg p-1">
            {(['web', 'email', 'phone', 'page'] as LinkType[]).map((type) => (
              <button
                key={type}
                onClick={() => setLinkType(type)}
                className={`flex-1 py-1.5 text-xs font-medium rounded-md transition-colors ${
                  linkType === type
                    ? 'bg-white text-primary-600 shadow-sm'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                {type === 'web' ? 'URL' : type === 'page' ? 'Page' : type.charAt(0).toUpperCase() + type.slice(1)}
              </button>
            ))}
          </div>

          {/* Link inputs */}
          <div className="space-y-3 mb-4">
            {linkType === 'web' && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">URL</label>
                <input
                  type="url"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://example.com"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
                />
              </div>
            )}

            {linkType === 'email' && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Email Address</label>
                <input
                  type="email"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="user@example.com"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
                />
              </div>
            )}

            {linkType === 'phone' && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Phone Number</label>
                <input
                  type="tel"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="+1 234 567 890"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
                />
              </div>
            )}

            {linkType === 'page' && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Go to Page</label>
                <input
                  type="number"
                  value={targetPage}
                  onChange={(e) => setTargetPage(e.target.value)}
                  min="1"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Title (optional)</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Link tooltip text"
                className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
              />
            </div>
          </div>

          {/* Actions */}
          <div className="flex gap-2">
            <button
              onClick={handleCancel}
              className="flex-1 py-2 text-sm font-medium text-slate-600 bg-slate-100 rounded-lg hover:bg-slate-200"
            >
              Cancel
            </button>
            <button
              onClick={handleSaveLink}
              disabled={(!url && linkType !== 'page') || loading}
              className="flex-1 py-2 text-sm font-medium text-white bg-primary-600 rounded-lg hover:bg-primary-700 disabled:opacity-50"
            >
              {loading ? 'Saving...' : 'Add Link'}
            </button>
          </div>
        </div>
      )}

      {/* Selection mode button (shown when tool is active but no dialog) */}
      {!showDialog && !isSelecting && (
        <div className="absolute top-20 left-1/2 -translate-x-1/2 bg-white rounded-xl shadow-lg border border-slate-200 p-4 z-50 w-72">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Add Link</h3>
            <button onClick={() => setActiveTool('select')} className="p-1 text-slate-400 hover:text-slate-600">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
          <p className="text-xs text-slate-500 mb-3">
            Select an area on the PDF to create a clickable link.
          </p>
          <button
            onClick={handleSelectArea}
            className="w-full py-2 text-sm font-medium text-white bg-primary-600 rounded-lg hover:bg-primary-700"
          >
            Select Link Area
          </button>
        </div>
      )}
    </>
  );
}
