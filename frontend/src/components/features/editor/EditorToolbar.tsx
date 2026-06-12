'use client';

import { useEditor, EditorTool } from '@/contexts/EditorContext';

const toolGroups = [
  {
    label: 'Edit',
    tools: [
      { id: 'select' as EditorTool, label: 'Select / Edit Text', shortcut: 'V' },
      { id: 'text' as EditorTool, label: 'Add Text', shortcut: 'T' },
    ],
  },
  {
    label: 'Annotate',
    tools: [
      { id: 'highlight-annot' as EditorTool, label: 'Highlight', shortcut: 'H' },
      { id: 'strikeout' as EditorTool, label: 'Strikethrough', shortcut: 'S' },
      { id: 'underline' as EditorTool, label: 'Underline', shortcut: 'U' },
      { id: 'draw' as EditorTool, label: 'Freehand Draw', shortcut: 'D' },
    ],
  },
  {
    label: 'Shapes',
    tools: [
      { id: 'rectangle' as EditorTool, label: 'Rectangle', shortcut: 'R' },
      { id: 'ellipse' as EditorTool, label: 'Ellipse', shortcut: 'E' },
      { id: 'line' as EditorTool, label: 'Line', shortcut: 'L' },
      { id: 'arrow' as EditorTool, label: 'Arrow', shortcut: 'A' },
    ],
  },
  {
    label: 'Modify',
    tools: [
      { id: 'whiteout' as EditorTool, label: 'Whiteout', shortcut: 'W' },
      { id: 'erase' as EditorTool, label: 'Erase', shortcut: 'X' },
    ],
  },
];

export function EditorToolbar() {
  const {
    activeTool,
    setActiveTool,
    editingEnabled,
    setEditingEnabled,
    undo,
    redo,
    canUndo,
    canRedo,
    strokeColor,
    setStrokeColor,
    strokeWidth,
    setStrokeWidth,
    fontSize,
    setFontSize,
    fontFamily,
    setFontFamily,
    setFindReplaceVisible,
    findReplaceVisible,
  } = useEditor();

  // Keyboard shortcuts
  const handleKeyDown = (e: KeyboardEvent) => {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
    if (!editingEnabled) return;

    const key = e.key.toLowerCase();
    if (e.ctrlKey || e.metaKey) {
      if (key === 'z' && !e.shiftKey) { e.preventDefault(); undo(); }
      if (key === 'z' && e.shiftKey) { e.preventDefault(); redo(); }
      if (key === 'y') { e.preventDefault(); redo(); }
      if (key === 'f') { e.preventDefault(); setFindReplaceVisible(!findReplaceVisible); }
      return;
    }

    const shortcuts: Record<string, EditorTool> = {
      v: 'select', t: 'text', h: 'highlight-annot', s: 'strikeout',
      u: 'underline', d: 'draw', r: 'rectangle', e: 'ellipse',
      l: 'line', a: 'arrow', w: 'whiteout', x: 'erase',
    };

    if (shortcuts[key]) {
      setActiveTool(shortcuts[key]);
    }
  };

  // Register keyboard shortcuts
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleKeyDown);
    window.addEventListener('keydown', handleKeyDown);
  }

  const getToolIcon = (toolId: EditorTool) => {
    const icons: Record<EditorTool, JSX.Element> = {
      select: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 15l-2 5L9 9l11 4-5 2zm0 0l5 5M7.188 2.239l.777 2.897M5.136 7.965l-2.898-.777M13.95 4.05l-2.122 2.122m-5.657 5.656l-2.12 2.122" /></svg>,
      text: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6V4h16v2M12 4v16M8 20h8" /></svg>,
      draw: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg>,
      image: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>,
      erase: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>,
      whiteout: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>,
      rectangle: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><rect x="3" y="3" width="18" height="18" rx="2" strokeWidth={2} /></svg>,
      ellipse: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><ellipse cx="12" cy="12" rx="9" ry="7" strokeWidth={2} /></svg>,
      line: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><line x1="4" y1="20" x2="20" y2="4" strokeWidth={2} /></svg>,
      arrow: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 8l4 4m0 0l-4 4m4-4H3" /></svg>,
      strikeout: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v4m0 8v4M4 12h16" /></svg>,
      underline: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 4v8a5 5 0 0010 0V4M5 20h14" /></svg>,
      'highlight-annot': <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10M12 3v12" /></svg>,
      link: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" /></svg>,
      signature: <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg>,
      'form-text': <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><rect x="3" y="6" width="18" height="12" rx="2" strokeWidth={2} /><path strokeLinecap="round" strokeWidth={2} d="M7 10h10M7 14h6" /></svg>,
      'form-checkbox': <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><rect x="3" y="3" width="18" height="18" rx="2" strokeWidth={2} /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4" /></svg>,
      'form-dropdown': <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><rect x="3" y="6" width="18" height="12" rx="2" strokeWidth={2} /><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10l4 4 4-4" /></svg>,
    };
    return icons[toolId] || <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><circle cx="12" cy="12" r="9" strokeWidth={2} /></svg>;
  };

  return (
    <div className="bg-white border-b border-slate-200 px-4 py-2 flex items-center gap-2 flex-shrink-0 flex-wrap">
      {/* Edit mode toggle */}
      <label className="flex items-center gap-2 cursor-pointer select-none">
        <button
          onClick={() => setEditingEnabled(!editingEnabled)}
          className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${
            editingEnabled ? 'bg-primary-600' : 'bg-slate-300'
          }`}
        >
          <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow-sm transition-transform ${editingEnabled ? 'translate-x-[1.125rem]' : 'translate-x-1'}`} />
        </button>
        <span className={`text-sm font-medium ${editingEnabled ? 'text-primary-700' : 'text-slate-500'}`}>
          Edit Mode
        </span>
      </label>

      <div className="w-px h-6 bg-slate-200" />

      {/* Tool groups */}
      {toolGroups.map((group) => (
        <div key={group.label} className="flex items-center gap-0.5">
          {group.tools.map((tool) => (
            <button
              key={tool.id}
              onClick={() => editingEnabled && setActiveTool(tool.id)}
              disabled={!editingEnabled}
              className={`p-1.5 rounded-lg transition-colors ${
                activeTool === tool.id && editingEnabled
                  ? 'bg-primary-50 text-primary-600'
                  : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100'
              } disabled:opacity-40 disabled:cursor-not-allowed`}
              title={`${tool.label} (${tool.shortcut})`}
            >
              {getToolIcon(tool.id)}
            </button>
          ))}
          <div className="w-px h-6 bg-slate-200 mx-1" />
        </div>
      ))}

      {/* Find & Replace */}
      <button
        onClick={() => editingEnabled && setFindReplaceVisible(!findReplaceVisible)}
        disabled={!editingEnabled}
        className={`p-1.5 rounded-lg transition-colors ${
          findReplaceVisible ? 'bg-primary-50 text-primary-600' : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100'
        } disabled:opacity-40 disabled:cursor-not-allowed`}
        title="Find & Replace (Ctrl+F)"
      >
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" /></svg>
      </button>

      <div className="w-px h-6 bg-slate-200" />

      {/* Undo / Redo */}
      <button onClick={undo} disabled={!canUndo || !editingEnabled} className="p-1.5 rounded-lg text-slate-500 hover:text-slate-700 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors" title="Undo (Ctrl+Z)">
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h10a8 8 0 018 8v2M3 10l6 6m-6-6l6-6" /></svg>
      </button>
      <button onClick={redo} disabled={!canRedo || !editingEnabled} className="p-1.5 rounded-lg text-slate-500 hover:text-slate-700 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors" title="Redo (Ctrl+Shift+Z)">
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 10H11a8 8 0 00-8 8v2m18-10l-6 6m6-6l-6-6" /></svg>
      </button>

      <div className="w-px h-6 bg-slate-200" />

      {/* Style settings */}
      {editingEnabled && (
        <>
          <div className="flex items-center gap-1.5">
            <label className="text-xs text-slate-500">Color</label>
            <input type="color" value={strokeColor} onChange={(e) => setStrokeColor(e.target.value)} className="w-6 h-6 rounded cursor-pointer border border-slate-300" title="Color" />
          </div>

          <div className="flex items-center gap-1.5">
            <label className="text-xs text-slate-500">Size</label>
            <select value={strokeWidth} onChange={(e) => setStrokeWidth(Number(e.target.value))} className="text-xs border border-slate-300 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-primary-500">
              <option value={1}>1px</option>
              <option value={2}>2px</option>
              <option value={3}>3px</option>
              <option value={5}>5px</option>
              <option value={8}>8px</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <label className="text-xs text-slate-500">Font</label>
            <select value={fontSize} onChange={(e) => setFontSize(Number(e.target.value))} className="text-xs border border-slate-300 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-primary-500">
              <option value={10}>10px</option>
              <option value={12}>12px</option>
              <option value={14}>14px</option>
              <option value={16}>16px</option>
              <option value={18}>18px</option>
              <option value={24}>24px</option>
              <option value={32}>32px</option>
              <option value={48}>48px</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <label className="text-xs text-slate-500">Typeface</label>
            <select value={fontFamily} onChange={(e) => setFontFamily(e.target.value)} className="text-xs border border-slate-300 rounded px-1.5 py-1 focus:outline-none focus:ring-1 focus:ring-primary-500 max-w-[120px]">
              <option value="helv">Helvetica</option>
              <option value="times">Times Roman</option>
              <option value="cour">Courier</option>
            </select>
          </div>
        </>
      )}
    </div>
  );
}
