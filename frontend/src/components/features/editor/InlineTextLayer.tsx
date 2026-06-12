'use client';

import { useState, useCallback, useRef, useEffect } from 'react';
import { useEditor, PdfTextBlock, PdfTextSpan } from '@/contexts/EditorContext';
import { api } from '@/services/api';

interface InlineTextLayerProps {
  pageNumber: number;
  pageWidth: number;
  pageHeight: number;
  documentId: string;
}

export function InlineTextLayer({
  pageNumber,
  pageWidth,
  pageHeight,
  documentId,
}: InlineTextLayerProps) {
  const {
    pdfTextBlocks,
    editingState,
    setEditingState,
    activeTool,
    strokeColor,
    fontSize,
    fontFamily,
    addPendingEdit,
    selectedShapeId,
    setSelectedShapeId,
  } = useEditor();

  const [hoveredSpan, setHoveredSpan] = useState<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Calculate scale from original page dimensions to rendered dimensions
  const pageData = pdfTextBlocks.find((p) => p.page_number === pageNumber);
  const originalWidth = pageData?.width || pageWidth;
  const originalHeight = pageData?.height || pageHeight;
  const scaleX = pageWidth / originalWidth;
  const scaleY = pageHeight / originalHeight;

  // Focus input when editing starts
  useEffect(() => {
    if (editingState.isEditingText && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [editingState.isEditingText, editingState.editingSpanId]);

  const handleSpanClick = useCallback(
    (span: PdfTextSpan, block: PdfTextBlock) => {
      if (activeTool === 'select' || activeTool === 'text') {
        // Start editing this span
        setEditingState({
          isEditingText: true,
          editingSpanId: span.span_id,
          editingText: span.text,
        });
      } else if (activeTool === 'whiteout') {
        // Add whiteout over this span
        addPendingEdit({
          type: 'whiteout',
          page_number: pageNumber,
          x: span.x,
          y: span.y,
          width: span.width,
          height: span.height,
        });
      } else if (activeTool === 'strikeout') {
        // Add strikeout annotation
        addPendingEdit({
          type: 'strikeout',
          page_number: pageNumber,
          x: span.x,
          y: span.y + span.height / 2,
          width: span.width,
          height: 2,
        });
      } else if (activeTool === 'underline') {
        // Add underline annotation
        addPendingEdit({
          type: 'underline',
          page_number: pageNumber,
          x: span.x,
          y: span.y + span.height,
          width: span.width,
          height: 2,
        });
      } else if (activeTool === 'highlight-annot') {
        // Add highlight
        addPendingEdit({
          type: 'highlight',
          page_number: pageNumber,
          x: span.x,
          y: span.y,
          width: span.width,
          height: span.height,
          color: strokeColor,
        });
      }
    },
    [activeTool, pageNumber, strokeColor, setEditingState, addPendingEdit]
  );

  const handleSpanHover = useCallback((spanId: string | null) => {
    setHoveredSpan(spanId);
  }, []);

  const handleEditComplete = useCallback(() => {
    if (!editingState.editingSpanId || !editingState.editingText) {
      setEditingState({ isEditingText: false, editingSpanId: null, editingText: '' });
      return;
    }

    // Find the original span to get its position
    let originalSpan: PdfTextSpan | null = null;
    for (const page of pdfTextBlocks) {
      for (const block of page.blocks) {
        for (const line of block.lines) {
          const span = line.spans.find((s) => s.span_id === editingState.editingSpanId);
          if (span) {
            originalSpan = span;
            break;
          }
        }
        if (originalSpan) break;
      }
      if (originalSpan) break;
    }

    if (originalSpan && editingState.editingText !== originalSpan.text) {
      // Add redact + insert operations
      addPendingEdit({
        type: 'redact',
        page_number: pageNumber,
        x: originalSpan.x,
        y: originalSpan.y,
        width: originalSpan.width,
        height: originalSpan.height,
      });

      addPendingEdit({
        type: 'insert',
        page_number: pageNumber,
        x: originalSpan.x,
        y: originalSpan.y,
        text: editingState.editingText,
        font: fontFamily,
        size: originalSpan.size || fontSize,
        color: strokeColor,
      });
    }

    setEditingState({ isEditingText: false, editingSpanId: null, editingText: '' });
  }, [editingState, pdfTextBlocks, pageNumber, fontFamily, fontSize, strokeColor, addPendingEdit, setEditingState]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === 'Escape') {
        setEditingState({ isEditingText: false, editingSpanId: null, editingText: '' });
      } else if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleEditComplete();
      }
    },
    [handleEditComplete, setEditingState]
  );

  if (!pageData || !pageData.blocks) {
    return null;
  }

  return (
    <div
      className="absolute inset-0 pointer-events-auto"
      style={{ width: pageWidth, height: pageHeight }}
    >
      {/* Render text blocks as editable overlays */}
      {pageData.blocks.map((block) =>
        block.lines.map((line) =>
          line.spans.map((span) => {
            const isEditing = editingState.editingSpanId === span.span_id;
            const isHovered = hoveredSpan === span.span_id;
            const isSelected = selectedShapeId === span.span_id;

            // Scale positions to rendered size
            const x = span.x * scaleX;
            const y = span.y * scaleY;
            const w = span.width * scaleX;
            const h = span.height * scaleY;

            // Convert PDF color (integer) to hex
            const colorInt = span.color || 0;
            const r = ((colorInt >> 16) & 255) / 255;
            const g = ((colorInt >> 8) & 255) / 255;
            const b = (colorInt & 255) / 255;
            const textColor = `rgb(${Math.round(r * 255)}, ${Math.round(g * 255)}, ${Math.round(b * 255)})`;

            if (isEditing) {
              return (
                <textarea
                  key={span.span_id}
                  ref={inputRef}
                  value={editingState.editingText}
                  onChange={(e) => setEditingState({ editingText: e.target.value })}
                  onKeyDown={handleKeyDown}
                  onBlur={handleEditComplete}
                  className="absolute border-2 border-primary-500 bg-white/90 resize-none overflow-hidden outline-none z-50"
                  style={{
                    left: x - 2,
                    top: y - 2,
                    width: w + 4,
                    height: h + 4,
                    fontSize: (span.size || 12) * scaleX,
                    fontFamily: 'inherit',
                    color: textColor,
                    lineHeight: 1.2,
                    padding: '2px 4px',
                    borderRadius: '2px',
                  }}
                />
              );
            }

            return (
              <div
                key={span.span_id}
                data-span-id={span.span_id}
                className={`absolute cursor-text transition-all duration-100 ${
                  isHovered
                    ? 'bg-primary-100/60 border border-primary-300/50'
                    : isSelected
                    ? 'bg-primary-200/40 border border-primary-400/50'
                    : 'hover:bg-primary-50/40'
                }`}
                style={{
                  left: x,
                  top: y,
                  width: w,
                  height: h,
                  borderRadius: '2px',
                }}
                onClick={() => handleSpanClick(span, block)}
                onMouseEnter={() => handleSpanHover(span.span_id)}
                onMouseLeave={() => handleSpanHover(null)}
                title={activeTool === 'select' || activeTool === 'text' ? 'Click to edit text' : `Text: "${span.text}"`}
              >
                {/* Invisible text for selection */}
                <span
                  className="absolute inset-0 select-none"
                  style={{
                    fontSize: (span.size || 12) * scaleX,
                    color: 'transparent',
                    lineHeight: 1.2,
                    padding: '2px 4px',
                    whiteSpace: 'pre',
                  }}
                >
                  {span.text}
                </span>
              </div>
            );
          })
        )
      )}

      {/* Visual indicators for pending edits */}
      {pdfTextBlocks
        .filter((p) => p.page_number === pageNumber)
        .flatMap((p) => p.blocks)
        .flatMap((b) => b.lines)
        .flatMap((l) => l.spans)
        .filter((span) => {
          // Check if this span has a pending edit
          return false; // Placeholder for visual feedback
        })
        .map((span) => (
          <div
            key={`pending-${span.span_id}`}
            className="absolute border border-dashed border-amber-400 bg-amber-100/30 pointer-events-none"
            style={{
              left: span.x * scaleX,
              top: span.y * scaleY,
              width: span.width * scaleX,
              height: span.height * scaleY,
              borderRadius: '2px',
            }}
          />
        ))}
    </div>
  );
}
