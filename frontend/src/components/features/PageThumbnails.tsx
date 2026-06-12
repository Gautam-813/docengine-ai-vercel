'use client';

import { useState, useCallback, useRef, useMemo } from 'react';
import { Document, Page } from 'react-pdf';

interface PageThumbnailsProps {
  fileUrl: string;
  numPages: number;
  currentPage: number;
  onPageClick: (page: number) => void;
}

export function PageThumbnails({
  fileUrl,
  numPages,
  currentPage,
  onPageClick,
}: PageThumbnailsProps) {
  const [loadedPages, setLoadedPages] = useState<Set<number>>(new Set());
  const pageRefs = useRef<Map<number, HTMLButtonElement>>(new Map());

  const THUMBNAIL_WIDTH = 140;

  // Pages to preload: current page ± 2
  const pagesToPreload = useMemo(() => {
    const pages = new Set<number>();
    for (let i = Math.max(1, currentPage - 2); i <= Math.min(numPages, currentPage + 2); i++) {
      pages.add(i);
    }
    return pages;
  }, [currentPage, numPages]);

  const onPageLoadSuccess = useCallback((pageNum: number) => {
    setLoadedPages((prev) => {
      const next = new Set(prev);
      next.add(pageNum);
      return next;
    });
  }, []);

  const handlePageClick = useCallback((pageNum: number) => {
    onPageClick(pageNum);
  }, [onPageClick]);

  // Auto-scroll to current page
  const currentPageRef = useCallback(
    (node: HTMLButtonElement | null, pageNum: number) => {
      if (node) {
        pageRefs.current.set(pageNum, node);
        if (pageNum === currentPage) {
          node.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
      } else {
        pageRefs.current.delete(pageNum);
      }
    },
    [currentPage]
  );

  return (
    <div className="h-full flex flex-col bg-white border-l border-slate-200">
      <div className="px-4 py-3 border-b border-slate-200">
        <h3 className="text-sm font-semibold text-slate-900">Pages</h3>
        <p className="text-xs text-slate-500 mt-0.5">{numPages} page{numPages !== 1 ? 's' : ''}</p>
      </div>
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        <Document file={fileUrl}>
          {Array.from({ length: numPages }, (_, i) => i + 1).map((pageNum) => {
            const isCurrent = pageNum === currentPage;
            const isLoaded = loadedPages.has(pageNum);
            const shouldRender = pagesToPreload.has(pageNum) || isLoaded;

            return (
              <button
                key={pageNum}
                ref={(node) => currentPageRef(node, pageNum)}
                onClick={() => handlePageClick(pageNum)}
                className={`
                  w-full rounded-lg overflow-hidden transition-all cursor-pointer
                  ${
                    isCurrent
                      ? 'ring-2 ring-primary-500 shadow-md'
                      : 'ring-1 ring-slate-200 hover:ring-slate-300 hover:shadow-sm'
                  }
                `}
              >
                <div className="relative bg-white">
                  {shouldRender ? (
                    <Page
                      pageNumber={pageNum}
                      width={THUMBNAIL_WIDTH}
                      onLoadSuccess={() => onPageLoadSuccess(pageNum)}
                      renderTextLayer={false}
                      renderAnnotationLayer={false}
                      className="block"
                    />
                  ) : (
                    <div
                      className="bg-slate-50 flex items-center justify-center"
                      style={{ height: THUMBNAIL_WIDTH * 1.4 }}
                    >
                      <span className="text-xs text-slate-400">Page {pageNum}</span>
                    </div>
                  )}
                  {/* Page number overlay */}
                  <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/40 to-transparent px-2 pb-1 pt-4">
                    <span className="text-[11px] text-white font-medium">
                      {pageNum}
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </Document>
      </div>
    </div>
  );
}
