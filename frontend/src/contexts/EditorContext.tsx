'use client';

import { createContext, useContext, useState, useCallback, useRef, ReactNode } from 'react';

// ── Types ──────────────────────────────────────────────────────────────────

export type EditorTool =
  | 'select'
  | 'text'
  | 'draw'
  | 'image'
  | 'erase'
  | 'whiteout'
  | 'rectangle'
  | 'ellipse'
  | 'line'
  | 'arrow'
  | 'strikeout'
  | 'underline'
  | 'highlight-annot'
  | 'link'
  | 'signature'
  | 'form-text'
  | 'form-checkbox'
  | 'form-dropdown';

export interface EditorShape {
  id: string;
  type: string;
  pageNumber: number;
  data: Record<string, unknown>;
  createdAt: number;
}

export interface EditorOperation {
  type: 'add' | 'remove' | 'modify';
  shapeId: string;
  shape?: EditorShape;
  previousData?: Record<string, unknown>;
  timestamp: number;
}

export interface LayerVisibility {
  pdfBackground: boolean;
  annotations: boolean;
  drawings: boolean;
  images: boolean;
  text: boolean;
  shapes: boolean;
  formFields: boolean;
}

export interface PdfTextBlock {
  block_id: string;
  x: number;
  y: number;
  width: number;
  height: number;
  lines: PdfTextLine[];
}

export interface PdfTextLine {
  line_id: string;
  x: number;
  y: number;
  width: number;
  height: number;
  spans: PdfTextSpan[];
}

export interface PdfTextSpan {
  span_id: string;
  text: string;
  x: number;
  y: number;
  width: number;
  height: number;
  font: string;
  size: number;
  color: number;
  flags: number;
  origin_x: number;
  origin_y: number;
}

export interface EditingState {
  isEditingText: boolean;
  editingSpanId: string | null;
  editingText: string;
}

interface EditorContextType {
  // Tool
  activeTool: EditorTool;
  setActiveTool: (tool: EditorTool) => void;
  editingEnabled: boolean;
  setEditingEnabled: (enabled: boolean) => void;

  // Shapes on current page
  shapes: EditorShape[];
  addShape: (shape: EditorShape) => void;
  removeShape: (id: string) => void;
  updateShape: (id: string, data: Record<string, unknown>) => void;
  getShapesForPage: (page: number) => EditorShape[];

  // Selection
  selectedShapeId: string | null;
  setSelectedShapeId: (id: string | null) => void;

  // Undo/Redo
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;

  // Layer visibility
  layerVisibility: LayerVisibility;
  toggleLayer: (layer: keyof LayerVisibility) => void;

  // Drawing settings
  strokeColor: string;
  setStrokeColor: (color: string) => void;
  strokeWidth: number;
  setStrokeWidth: (width: number) => void;
  fontSize: number;
  setFontSize: (size: number) => void;
  fontFamily: string;
  setFontFamily: (font: string) => void;

  // Inline text editing
  pdfTextBlocks: PdfTextBlock[];
  setPdfTextBlocks: (blocks: PdfTextBlock[]) => void;
  editingState: EditingState;
  setEditingState: (state: Partial<EditingState>) => void;
  pendingEdits: Array<{ type: string; page_number: number; [key: string]: unknown }>;
  addPendingEdit: (edit: { type: string; page_number: number; [key: string]: unknown }) => void;
  clearPendingEdits: () => void;

  // Find & Replace
  findReplaceVisible: boolean;
  setFindReplaceVisible: (visible: boolean) => void;
}

const defaultLayerVisibility: LayerVisibility = {
  pdfBackground: true,
  annotations: true,
  drawings: true,
  images: true,
  text: true,
  shapes: true,
  formFields: true,
};

const EditorContext = createContext<EditorContextType | undefined>(undefined);

function generateShapeId(): string {
  return crypto.randomUUID?.() || `shape_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
}

export function EditorProvider({ children }: { children: ReactNode }) {
  const [activeTool, setActiveTool] = useState<EditorTool>('select');
  const [editingEnabled, setEditingEnabled] = useState(false);
  const [shapes, setShapes] = useState<EditorShape[]>([]);
  const [selectedShapeId, setSelectedShapeId] = useState<string | null>(null);
  const [layerVisibility, setLayerVisibility] = useState<LayerVisibility>(defaultLayerVisibility);
  const [strokeColor, setStrokeColor] = useState('#2563eb');
  const [strokeWidth, setStrokeWidth] = useState(3);
  const [fontSize, setFontSize] = useState(18);
  const [fontFamily, setFontFamily] = useState('helv');

  // Inline text editing state
  const [pdfTextBlocks, setPdfTextBlocks] = useState<PdfTextBlock[]>([]);
  const [editingState, setEditingState] = useState<EditingState>({
    isEditingText: false,
    editingSpanId: null,
    editingText: '',
  });
  const [pendingEdits, setPendingEdits] = useState<Array<{ type: string; page_number: number; [key: string]: unknown }>>([]);

  // Find & Replace
  const [findReplaceVisible, setFindReplaceVisible] = useState(false);

  // Undo/Redo stacks
  const undoStack = useRef<EditorOperation[]>([]);
  const redoStack = useRef<EditorOperation[]>([]);
  const [canUndo, setCanUndo] = useState(false);
  const [canRedo, setCanRedo] = useState(false);

  const updateUndoRedoState = useCallback(() => {
    setCanUndo(undoStack.current.length > 0);
    setCanRedo(redoStack.current.length > 0);
  }, []);

  const pushUndo = useCallback((op: EditorOperation) => {
    undoStack.current.push(op);
    redoStack.current = [];
    updateUndoRedoState();
  }, [updateUndoRedoState]);

  const addShape = useCallback((shape: EditorShape) => {
    setShapes((prev) => [...prev, shape]);
    pushUndo({ type: 'add', shapeId: shape.id, shape, timestamp: Date.now() });
  }, [pushUndo]);

  const removeShape = useCallback((id: string) => {
    setShapes((prev) => {
      const shape = prev.find((s) => s.id === id);
      if (shape) {
        pushUndo({ type: 'remove', shapeId: id, shape, timestamp: Date.now() });
      }
      return prev.filter((s) => s.id !== id);
    });
    setSelectedShapeId((prev) => (prev === id ? null : prev));
  }, [pushUndo]);

  const updateShape = useCallback((id: string, data: Record<string, unknown>) => {
    setShapes((prev) => {
      const shape = prev.find((s) => s.id === id);
      if (shape) {
        pushUndo({
          type: 'modify',
          shapeId: id,
          previousData: { ...shape.data },
          timestamp: Date.now(),
        });
      }
      return prev.map((s) => (s.id === id ? { ...s, data: { ...s.data, ...data } } : s));
    });
  }, [pushUndo]);

  const getShapesForPage = useCallback(
    (page: number) => shapes.filter((s) => s.pageNumber === page),
    [shapes]
  );

  const addPendingEdit = useCallback((edit: { type: string; page_number: number; [key: string]: unknown }) => {
    setPendingEdits((prev) => [...prev, edit]);
  }, []);

  const clearPendingEdits = useCallback(() => {
    setPendingEdits([]);
  }, []);

  const undo = useCallback(() => {
    const op = undoStack.current.pop();
    if (!op) return;

    switch (op.type) {
      case 'add':
        setShapes((prev) => prev.filter((s) => s.id !== op.shapeId));
        redoStack.current.push(op);
        break;
      case 'remove':
        if (op.shape) {
          setShapes((prev) => [...prev, op.shape!]);
          redoStack.current.push(op);
        }
        break;
      case 'modify':
        setShapes((prev) =>
          prev.map((s) =>
            s.id === op.shapeId && op.previousData
              ? { ...s, data: { ...s.data, ...op.previousData } }
              : s
          )
        );
        redoStack.current.push(op);
        break;
    }
    updateUndoRedoState();
  }, [updateUndoRedoState]);

  const redo = useCallback(() => {
    const op = redoStack.current.pop();
    if (!op) return;

    switch (op.type) {
      case 'add':
        if (op.shape) {
          setShapes((prev) => [...prev, op.shape!]);
          undoStack.current.push(op);
        }
        break;
      case 'remove':
        setShapes((prev) => prev.filter((s) => s.id !== op.shapeId));
        undoStack.current.push(op);
        break;
      case 'modify':
        setShapes((prev) =>
          prev.map((s) =>
            s.id === op.shapeId ? { ...s, data: { ...s.data, ...op.previousData } } : s
          )
        );
        undoStack.current.push(op);
        break;
    }
    updateUndoRedoState();
  }, [updateUndoRedoState]);

  const toggleLayer = useCallback((layer: keyof LayerVisibility) => {
    setLayerVisibility((prev) => ({ ...prev, [layer]: !prev[layer] }));
  }, []);

  return (
    <EditorContext.Provider
      value={{
        activeTool,
        setActiveTool,
        editingEnabled,
        setEditingEnabled,
        shapes,
        addShape,
        removeShape,
        updateShape,
        getShapesForPage,
        selectedShapeId,
        setSelectedShapeId,
        undo,
        redo,
        canUndo,
        canRedo,
        layerVisibility,
        toggleLayer,
        strokeColor,
        setStrokeColor,
        strokeWidth,
        setStrokeWidth,
        fontSize,
        setFontSize,
        fontFamily,
        setFontFamily,
        pdfTextBlocks,
        setPdfTextBlocks,
        editingState,
        setEditingState: (state) => setEditingState((prev) => ({ ...prev, ...state })),
        pendingEdits,
        addPendingEdit,
        clearPendingEdits,
        findReplaceVisible,
        setFindReplaceVisible,
      }}
    >
      {children}
    </EditorContext.Provider>
  );
}

export function useEditor() {
  const context = useContext(EditorContext);
  if (context === undefined) {
    throw new Error('useEditor must be used within an EditorProvider');
  }
  return context;
}
