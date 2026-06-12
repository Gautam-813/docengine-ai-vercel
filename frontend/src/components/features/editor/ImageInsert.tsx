'use client';

import { useState, useCallback, useRef } from 'react';
import { useEditor } from '@/contexts/EditorContext';

interface ImageInsertProps {
  documentId: string;
}

export function ImageInsert({ documentId }: ImageInsertProps) {
  const { activeTool, setActiveTool, addShape, pageNumber } = useEditor();
  const [images, setImages] = useState<Array<{ id: string; url: string; name: string }>>([]);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    setUploading(true);

    for (const file of Array.from(files)) {
      const reader = new FileReader();
      reader.onload = (event) => {
        const url = event.target?.result as string;
        setImages((prev) => [
          ...prev,
          {
            id: `img_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
            url,
            name: file.name,
          },
        ]);
      };
      reader.readAsDataURL(file);
    }

    setUploading(false);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }, []);

  const handlePlaceImage = useCallback((img: { id: string; url: string; name: string }) => {
    addShape({
      id: `image_${Date.now()}`,
      type: 'image',
      pageNumber,
      data: {
        imageUrl: img.url,
        imageName: img.name,
        x: 100,
        y: 100,
        width: 200,
        height: 150,
      },
      createdAt: Date.now(),
    });
    setActiveTool('select');
  }, [addShape, pageNumber, setActiveTool]);

  const handlePaste = useCallback((e: React.ClipboardEvent) => {
    const items = e.clipboardData.items;
    for (const item of Array.from(items)) {
      if (item.type.startsWith('image/')) {
        const file = item.getAsFile();
        if (file) {
          const reader = new FileReader();
          reader.onload = (event) => {
            const url = event.target?.result as string;
            setImages((prev) => [
              ...prev,
              {
                id: `img_${Date.now()}`,
                url,
                name: 'Pasted image',
              },
            ]);
          };
          reader.readAsDataURL(file);
        }
      }
    }
  }, []);

  if (activeTool !== 'image') return null;

  return (
    <div
      className="absolute top-20 left-1/2 -translate-x-1/2 bg-white rounded-xl shadow-lg border border-slate-200 p-4 z-50 w-96"
      onPaste={handlePaste}
      tabIndex={0}
    >
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-sm font-semibold text-slate-900">Add Image</h3>
        <button
          onClick={() => setActiveTool('select')}
          className="p-1 text-slate-400 hover:text-slate-600"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* Upload area */}
      <div
        className="border-2 border-dashed border-slate-200 rounded-lg p-6 text-center mb-3 hover:border-primary-300 transition-colors cursor-pointer"
        onClick={() => fileInputRef.current?.click()}
      >
        <svg className="w-8 h-8 text-slate-400 mx-auto mb-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
        </svg>
        <p className="text-sm text-slate-600 font-medium">Upload Image</p>
        <p className="text-xs text-slate-400 mt-1">Click or drag & drop</p>
        <p className="text-xs text-slate-400">You can also paste from clipboard (Ctrl+V)</p>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        multiple
        className="hidden"
        onChange={handleFileSelect}
      />

      {/* Uploaded images */}
      {images.length > 0 && (
        <div>
          <p className="text-xs text-slate-500 mb-2">Your images</p>
          <div className="grid grid-cols-3 gap-2">
            {images.map((img) => (
              <button
                key={img.id}
                onClick={() => handlePlaceImage(img)}
                className="border border-slate-200 rounded-lg p-1 hover:border-primary-300 hover:bg-primary-50 transition-colors group relative"
              >
                <img
                  src={img.url}
                  alt={img.name}
                  className="w-full h-16 object-cover rounded"
                />
                <div className="absolute inset-0 bg-black/0 group-hover:bg-black/10 transition-colors rounded-lg flex items-center justify-center">
                  <span className="text-xs text-white opacity-0 group-hover:opacity-100 transition-opacity bg-black/50 px-2 py-0.5 rounded">
                    Click to place
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {uploading && (
        <div className="text-center py-2">
          <div className="animate-spin w-5 h-5 border-2 border-primary-200 border-t-primary-600 rounded-full mx-auto" />
        </div>
      )}
    </div>
  );
}
