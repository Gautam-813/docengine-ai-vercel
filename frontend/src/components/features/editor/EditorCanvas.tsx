'use client';

import { useState, useCallback, useRef, useEffect } from 'react';
import { Stage, Layer, Rect, Text, Line, Transformer, Group } from 'react-konva';
import Konva from 'konva';
import { useEditor, EditorShape } from '@/contexts/EditorContext';

interface EditorCanvasProps {
  pageNumber: number;
  pageWidth: number;
  pageHeight: number;
  containerRef: React.RefObject<HTMLDivElement | null>;
}

export function EditorCanvas({ pageNumber, pageWidth, pageHeight, containerRef }: EditorCanvasProps) {
  const {
    activeTool,
    shapes,
    addShape,
    removeShape,
    updateShape,
    selectedShapeId,
    setSelectedShapeId,
    layerVisibility,
    strokeColor,
    strokeWidth,
    fontSize,
  } = useEditor();

  const [isDrawing, setIsDrawing] = useState(false);
  const [currentLine, setCurrentLine] = useState<number[]>([]);

  const stageRef = useRef<Konva.Stage>(null);
  const transformerRef = useRef<Konva.Transformer>(null);

  // Sync transformer with selected shape
  useEffect(() => {
    if (!transformerRef.current || !stageRef.current) return;
    const stage = stageRef.current;
    const selectedNode = stage.findOne(`#${selectedShapeId}`);
    if (selectedNode) {
      transformerRef.current.nodes([selectedNode]);
      transformerRef.current.getLayer()?.batchDraw();
    } else {
      transformerRef.current.nodes([]);
      transformerRef.current.getLayer()?.batchDraw();
    }
  }, [selectedShapeId, shapes]);

  const pageShapes = shapes.filter((s) => s.pageNumber === pageNumber);

  // ── Drawing handlers ──────────────────────────────────────────────────

  const handleMouseDown = useCallback(
    (e: Konva.KonvaEvent<MouseEvent>) => {
      if (activeTool === 'select') {
        // Click on empty space deselects
        if (e.target === e.target.getStage()) {
          setSelectedShapeId(null);
        }
        return;
      }

      if (activeTool === 'draw') {
        setIsDrawing(true);
        const pos = e.target.getStage()?.getPointerPosition();
        if (pos) {
          setCurrentLine([pos.x, pos.y]);
        }
        return;
      }

      if (activeTool === 'text') {
        const pos = e.target.getStage()?.getPointerPosition();
        if (pos) {
          const newShape: EditorShape = {
            id: `shape_${Date.now()}`,
            type: 'text',
            pageNumber,
            data: {
              x: pos.x,
              y: pos.y,
              text: 'Double-click to edit',
              fontSize,
              fill: strokeColor,
              width: 200,
            },
            createdAt: Date.now(),
          };
          addShape(newShape);
          setSelectedShapeId(newShape.id);
        }
        return;
      }

      if (activeTool === 'erase') {
        // Find shape under cursor and remove it
        const target = e.target;
        const shapeId = target.id() || target.findAncestor('Group')?.id();
        // Ignore clicks on the stage itself or transformer components
        if (shapeId && target.getStage() && target !== target.getStage()) {
          removeShape(shapeId);
        }
        return;
      }
    },
    [activeTool, pageNumber, strokeColor, fontSize, addShape, removeShape, setSelectedShapeId]
  );

  const handleMouseMove = useCallback(
    (e: Konva.KonvaEvent<MouseEvent>) => {
      if (!isDrawing || activeTool !== 'draw') return;

      const pos = e.target.getStage()?.getPointerPosition();
      if (pos) {
        setCurrentLine((prev) => [...prev, pos.x, pos.y]);
      }
    },
    [isDrawing, activeTool]
  );

  const handleMouseUp = useCallback(() => {
    if (isDrawing && activeTool === 'draw' && currentLine.length >= 4) {
      const newShape: EditorShape = {
        id: `shape_${Date.now()}`,
        type: 'drawing',
        pageNumber,
        data: {
          points: currentLine,
          stroke: strokeColor,
          strokeWidth,
          tension: 0.5,
          lineCap: 'round',
          lineJoin: 'round',
        },
        createdAt: Date.now(),
      };
      addShape(newShape);
    }
    setIsDrawing(false);
    setCurrentLine([]);
  }, [isDrawing, activeTool, currentLine, pageNumber, strokeColor, strokeWidth, addShape]);

  const handleDragEnd = useCallback(
    (e: Konva.KonvaEvent<DragEvent>, shapeId: string) => {
      const node = e.target;
      updateShape(shapeId, {
        x: node.x(),
        y: node.y(),
      });
    },
    [updateShape]
  );

  const handleTransformEnd = useCallback(
    (e: Konva.KonvaEvent<Event>, shapeId: string) => {
      const node = e.target;
      const scaleX = node.scaleX();
      const scaleY = node.scaleY();

      // Reset scale and apply as width/height changes
      node.scaleX(1);
      node.scaleY(1);

      updateShape(shapeId, {
        x: node.x(),
        y: node.y(),
        width: Math.max(5, node.width() * scaleX),
        height: Math.max(5, node.height() * scaleY),
      });
    },
    [updateShape]
  );

  // ── Render shape by type ──────────────────────────────────────────────

  const renderShape = useCallback(
    (shape: EditorShape) => {
      const isSelected = shape.id === selectedShapeId;
      const baseProps = {
        id: shape.id,
        key: shape.id,
        draggable: activeTool === 'select',
        onDragEnd: (e: Konva.KonvaEvent<DragEvent>) => handleDragEnd(e, shape.id),
        onClick: () => setSelectedShapeId(shape.id),
        onTap: () => setSelectedShapeId(shape.id),
      };

      switch (shape.type) {
        case 'text': {
          const { x, y, text, fontSize: fSize, fill, width: w, height: h } = shape.data as Record<string, unknown>;
          return (
            <Group {...baseProps} x={x as number} y={y as number}>
              <Rect
                width={w as number || 200}
                height={h as number || (fSize as number || 18) * 1.4}
                fill="white"
                opacity={0.8}
                cornerRadius={4}
                stroke={isSelected ? '#2563eb' : 'transparent'}
                strokeWidth={isSelected ? 1 : 0}
              />
              <Text
                text={text as string || 'Text'}
                fontSize={fSize as number || 18}
                fill={fill as string || '#000'}
                width={w as number || 200}
                padding={8}
                onDblClick={() => {
                  const newText = prompt('Edit text:', text as string);
                  if (newText !== null) {
                    updateShape(shape.id, { text: newText });
                  }
                }}
                onDblTap={() => {
                  const newText = prompt('Edit text:', text as string);
                  if (newText !== null) {
                    updateShape(shape.id, { text: newText });
                  }
                }}
              />
            </Group>
          );
        }

        case 'drawing': {
          const { points, stroke, strokeWidth: sw, tension, lineCap, lineJoin } = shape.data as Record<string, unknown>;
          return (
            <Line
              {...baseProps}
              points={points as number[]}
              stroke={stroke as string || '#2563eb'}
              strokeWidth={sw as number || 3}
              tension={tension as number || 0.5}
              lineCap={(lineCap as Konva.LineConfig['lineCap']) || 'round'}
              lineJoin={(lineJoin as Konva.LineConfig['lineJoin']) || 'round'}
              hitStrokeWidth={20}
            />
          );
        }

        case 'image': {
          return (
            <Group {...baseProps}>
              <Rect
                width={200}
                height={150}
                fill="#e2e8f0"
                stroke={isSelected ? '#2563eb' : '#94a3b8'}
                strokeWidth={isSelected ? 2 : 1}
                cornerRadius={4}
              />
              <Text
                text="Image"
                x={70}
                y={60}
                fontSize={14}
                fill="#64748b"
              />
            </Group>
          );
        }

        case 'highlight': {
          const { x, y, width: w, height: h, fill } = shape.data as Record<string, unknown>;
          return (
            <Rect
              {...baseProps}
              x={x as number}
              y={y as number}
              width={w as number || 100}
              height={h as number || 30}
              fill={fill as string || '#fde047'}
              opacity={0.4}
              cornerRadius={2}
            />
          );
        }

        default:
          return null;
      }
    },
    [activeTool, selectedShapeId, handleDragEnd, updateShape, setSelectedShapeId]
  );

  // ── Cursor style ──────────────────────────────────────────────────────

  const getCursorStyle = () => {
    switch (activeTool) {
      case 'select': return 'default';
      case 'text': return 'text';
      case 'draw': return 'crosshair';
      case 'image': return 'copy';
      case 'erase': return 'not-allowed';
      default: return 'default';
    }
  };

  if (pageWidth === 0 || pageHeight === 0) return null;

  return (
    <div
      className="absolute inset-0 pointer-events-auto"
      style={{ cursor: getCursorStyle() }}
    >
      <Stage
        ref={stageRef}
        width={pageWidth}
        height={pageHeight}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
      >
        <Layer>
          {/* Current line being drawn */}
          {isDrawing && activeTool === 'draw' && currentLine.length >= 4 && (
            <Line
              points={currentLine}
              stroke={strokeColor}
              strokeWidth={strokeWidth}
              tension={0.5}
              lineCap="round"
              lineJoin="round"
            />
          )}

          {/* Rendered shapes */}
          {pageShapes.map(renderShape)}

          {/* Transformer for selected shape */}
          {selectedShapeId && activeTool === 'select' && (
            <Transformer
              ref={transformerRef}
              boundBoxFunc={(oldBox, newBox) => {
                if (newBox.width < 10 || newBox.height < 10) return oldBox;
                return newBox;
              }}
              onTransformEnd={(e) => handleTransformEnd(e, selectedShapeId)}
            />
          )}
        </Layer>
      </Stage>
    </div>
  );
}
