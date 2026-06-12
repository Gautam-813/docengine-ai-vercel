'use client';

import { useState, useCallback } from 'react';
import { useEditor } from '@/contexts/EditorContext';
import { api } from '@/services/api';

interface FindReplacePanelProps {
  documentId: string;
}

export function FindReplacePanel({ documentId }: FindReplacePanelProps) {
  const { findReplaceVisible, setFindReplaceVisible } = useEditor();
  const [findText, setFindText] = useState('');
  const [replaceText, setReplaceText] = useState('');
  const [caseSensitive, setCaseSensitive] = useState(false);
  const [results, setResults] = useState<Array<{ page: number; x: number; y: number; original: string }>>([]);
  const [loading, setLoading] = useState(false);
  const [applied, setApplied] = useState(false);

  const handleFind = useCallback(async () => {
    if (!findText.trim()) return;

    setLoading(true);
    try {
      // Just search, don't replace yet
      const response = await api.findAndReplace(documentId, findText, findText, undefined, caseSensitive);
      setResults(response.replacements || []);
    } catch (err) {
      console.error('Find failed:', err);
    } finally {
      setLoading(false);
    }
  }, [documentId, findText, caseSensitive]);

  const handleReplaceAll = useCallback(async () => {
    if (!findText.trim()) return;

    setLoading(true);
    try {
      const response = await api.findAndReplace(documentId, findText, replaceText, undefined, caseSensitive);
      setResults(response.replacements || []);
      setApplied(true);
      setTimeout(() => setApplied(false), 2000);
    } catch (err) {
      console.error('Replace failed:', err);
    } finally {
      setLoading(false);
    }
  }, [documentId, findText, replaceText, caseSensitive]);

  if (!findReplaceVisible) return null;

  return (
    <div className="bg-white border-b border-slate-200 px-4 py-3">
      <div className="flex items-center gap-2 mb-2">
        <h3 className="text-sm font-semibold text-slate-900">Find & Replace</h3>
        <button
          onClick={() => setFindReplaceVisible(false)}
          className="ml-auto p-1 text-slate-400 hover:text-slate-600"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={findText}
            onChange={(e) => setFindText(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleFind()}
            placeholder="Find text..."
            className="flex-1 px-3 py-1.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
          />
          <label className="flex items-center gap-1.5 text-xs text-slate-500 cursor-pointer">
            <input
              type="checkbox"
              checked={caseSensitive}
              onChange={(e) => setCaseSensitive(e.target.checked)}
              className="rounded border-slate-300"
            />
            Match case
          </label>
        </div>

        <div className="flex items-center gap-2">
          <input
            type="text"
            value={replaceText}
            onChange={(e) => setReplaceText(e.target.value)}
            placeholder="Replace with..."
            className="flex-1 px-3 py-1.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-primary-500"
          />
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleFind}
            disabled={!findText.trim() || loading}
            className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 rounded-lg hover:bg-slate-200 disabled:opacity-50"
          >
            Find
          </button>
          <button
            onClick={handleReplaceAll}
            disabled={!findText.trim() || loading}
            className="px-3 py-1.5 text-xs font-medium text-white bg-primary-600 rounded-lg hover:bg-primary-700 disabled:opacity-50"
          >
            {loading ? 'Working...' : applied ? 'Applied!' : 'Replace All'}
          </button>
          {results.length > 0 && (
            <span className="text-xs text-slate-500">
              {results.length} match{results.length !== 1 ? 'es' : ''} found
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
