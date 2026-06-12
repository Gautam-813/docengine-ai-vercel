'use client';

import { ReactNode, useState } from 'react';
import Link from 'next/link';

interface WorkspaceLayoutProps {
  children: ReactNode;
  documentName?: string;
  rightPanel?: ReactNode;
  onExport?: () => void;
  exporting?: boolean;
}

export function WorkspaceLayout({ children, documentName = 'Untitled', rightPanel, onExport, exporting }: WorkspaceLayoutProps) {
  const [showRightPanel, setShowRightPanel] = useState(true);

  return (
    <div className="h-screen flex flex-col bg-slate-50">
      {/* Top toolbar */}
      <header className="h-14 bg-white border-b border-slate-200 flex items-center px-4 gap-3 flex-shrink-0">
        <Link href="/dashboard" className="text-slate-400 hover:text-slate-600 transition-colors">
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
        </Link>
        <div className="h-6 w-px bg-slate-200" />
        <span className="text-sm font-medium text-slate-900 truncate">{documentName}</span>
        <div className="flex-1" />

        {/* Toolbar actions */}
        <button className="text-slate-600 hover:text-slate-900 p-2 rounded-lg hover:bg-slate-100 transition-colors" title="Undo">
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6" />
          </svg>
        </button>
        <button className="text-slate-600 hover:text-slate-900 p-2 rounded-lg hover:bg-slate-100 transition-colors" title="Redo">
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M21 10H11a8 8 0 00-8 8v2m18-10l-6 6m6-6l-6-6" />
          </svg>
        </button>
        <div className="h-6 w-px bg-slate-200" />
        <button
          onClick={() => setShowRightPanel(!showRightPanel)}
          className="text-slate-600 hover:text-slate-900 p-2 rounded-lg hover:bg-slate-100 transition-colors"
          title="Toggle panel"
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 6h16M4 12h16M4 18h7" />
          </svg>
        </button>
        <button
          onClick={onExport}
          disabled={exporting}
          className="bg-primary-600 text-white px-4 py-1.5 rounded-lg text-sm font-medium hover:bg-primary-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
        >
          {exporting ? (
            <>
              <svg className="animate-spin h-4 w-4" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Exporting...
            </>
          ) : (
            'Export'
          )}
        </button>
      </header>

      {/* Main workspace */}
      <div className="flex-1 flex min-h-0">
        {/* Document viewport */}
        <div className="flex-1 overflow-auto bg-slate-100 flex items-start justify-center p-8">
          {children}
        </div>

        {/* Right panel */}
        {rightPanel && showRightPanel && (
          <div className="w-80 bg-white border-l border-slate-200 overflow-y-auto flex-shrink-0">
            {rightPanel}
          </div>
        )}
      </div>
    </div>
  );
}
