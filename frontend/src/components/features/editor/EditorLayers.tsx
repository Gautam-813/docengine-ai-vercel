'use client';

import { useEditor, LayerVisibility } from '@/contexts/EditorContext';

const layers: { key: keyof LayerVisibility; label: string; color: string }[] = [
  { key: 'pdfBackground', label: 'PDF Background', color: 'bg-slate-400' },
  { key: 'annotations', label: 'Annotations', color: 'bg-amber-400' },
  { key: 'text', label: 'Text', color: 'bg-blue-400' },
  { key: 'drawings', label: 'Drawings', color: 'bg-emerald-400' },
  { key: 'images', label: 'Images', color: 'bg-purple-400' },
];

export function EditorLayers() {
  const { layerVisibility, toggleLayer, shapes } = useEditor();

  return (
    <div className="border-t border-slate-200">
      <div className="px-4 py-3 border-b border-slate-200">
        <h3 className="text-sm font-semibold text-slate-900">Layers</h3>
        <p className="text-xs text-slate-500 mt-0.5">
          {shapes.length} annotation{shapes.length !== 1 ? 's' : ''}
        </p>
      </div>
      <div className="px-4 py-3 space-y-1.5">
        {layers.map((layer) => (
          <label
            key={layer.key}
            className="flex items-center gap-3 px-2 py-2 rounded-lg hover:bg-slate-50 cursor-pointer transition-colors group"
          >
            <button
              onClick={() => toggleLayer(layer.key)}
              className={`relative inline-flex h-5 w-9 flex-shrink-0 items-center rounded-full transition-colors ${
                layerVisibility[layer.key] ? 'bg-primary-500' : 'bg-slate-300'
              }`}
            >
              <span
                className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow-sm transition-transform ${
                  layerVisibility[layer.key] ? 'translate-x-4' : 'translate-x-0.5'
                }`}
              />
            </button>
            <div className="flex items-center gap-2 min-w-0 flex-1">
              <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${layer.color}`} />
              <span className="text-sm text-slate-700 group-hover:text-slate-900 transition-colors truncate">
                {layer.label}
              </span>
            </div>
          </label>
        ))}
      </div>
    </div>
  );
}
