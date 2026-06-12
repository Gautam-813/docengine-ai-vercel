const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

interface ApiError {
  error: string;
  message: string;
  code: string;
}

type OnRefreshFailed = () => void;

class ApiClient {
  private baseUrl: string;
  private refreshPromise: Promise<boolean> | null = null;
  private onRefreshFailed: OnRefreshFailed | null = null;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  /** Set a callback that fires when token refresh fails (user gets logged out) */
  setOnRefreshFailed(callback: OnRefreshFailed) {
    this.onRefreshFailed = callback;
  }

  /** Public method to attempt token refresh (used by AuthContext on startup) */
  async tryRefreshToken(): Promise<boolean> {
    return this.refreshToken();
  }

  private getToken(): string | null {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('access_token');
    }
    return null;
  }

  private async refreshToken(): Promise<boolean> {
    // Prevent multiple simultaneous refresh attempts
    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    this.refreshPromise = this._doRefresh();
    const result = await this.refreshPromise;
    this.refreshPromise = null;
    return result;
  }

  private async _doRefresh(): Promise<boolean> {
    const refreshToken = localStorage.getItem('refresh_token');
    if (!refreshToken) return false;

    try {
      const response = await fetch(`${this.baseUrl}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });

      if (!response.ok) return false;

      const data = await response.json();
      localStorage.setItem('access_token', data.access_token);
      localStorage.setItem('refresh_token', data.refresh_token);
      return true;
    } catch {
      return false;
    }
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    _retried = false
  ): Promise<T> {
    const token = this.getToken();
    const headers: Record<string, string> = {
      ...((options.headers as Record<string, string>) || {}),
    };

    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    if (!(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
    }

    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers,
    });

    if (!response.ok) {
      // If 401 and we haven't retried yet, try refreshing the token
      if (response.status === 401 && !_retried) {
        const refreshed = await this.refreshToken();
        if (refreshed) {
          // Retry the original request with the new token
          return this.request<T>(endpoint, options, true);
        }
        // Refresh failed — call the logout callback
        if (this.onRefreshFailed) {
          this.onRefreshFailed();
        }
      }

      const error: ApiError = await response.json().catch(() => ({
        error: 'unknown',
        message: 'An unexpected error occurred',
        code: 'UNKNOWN_ERROR',
      }));
      throw error;
    }

    return response.json();
  }

  // Auth
  async register(data: { name: string; email: string; password: string }) {
    return this.request<{ user_id: string; access_token: string; refresh_token: string }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async login(data: { email: string; password: string }) {
    return this.request<{ access_token: string; refresh_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getMe() {
    return this.request<{ id: string; name: string; email: string; plan: string }>('/auth/me');
  }

  // Documents
  async uploadDocument(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<{ document_id: string; status: string; document_type?: string; message: string }>('/documents/upload', {
      method: 'POST',
      body: formData,
    });
  }

  async listDocuments() {
    return this.request<Array<{ id: string; name: string; created_at: string; file_size?: number; page_count?: number; document_type?: string; status: string; thumbnail_url?: string }>>('/documents');
  }

  async getDocument(id: string) {
    return this.request<{ id: string; name: string; pages: number; status: string; file_size: number; document_type: string; width: number; height: number; has_text: boolean; created_at: string; updated_at: string }>(`/documents/${id}`);
  }

  async deleteDocument(id: string) {
    return this.request<{ message: string }>(`/documents/${id}`, { method: 'DELETE' });
  }

  async getDocumentDownloadUrl(id: string) {
    return `${this.baseUrl}/documents/${id}/download`;
  }

  async getDocumentPreview(id: string, pageNum: number = 1) {
    return `${this.baseUrl}/documents/${id}/preview/${pageNum}`;
  }

  async analyzeDocument(id: string) {
    return this.request<{ type: string; pages: number; width: number; height: number; has_text: boolean; file_size: number }>(`/documents/${id}/analyze`);
  }

  // Editor
  async saveOperation(data: { document_id: string; type: string; data: Record<string, unknown> }) {
    return this.request<{ success: boolean }>('/editor/operation', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getEditHistory(documentId: string) {
    return this.request<Array<Record<string, unknown>>>(`/editor/history/${documentId}`);
  }

  async undoOperation() {
    return this.request<{ success: boolean }>('/editor/undo', { method: 'POST' });
  }

  // AI
  async aiCommand(data: { document_id: string; prompt: string }) {
    return this.request<{ operations: Array<Record<string, unknown>>; explanation: string }>('/ai/command', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async aiChat(data: { document_id: string; message: string }) {
    return this.request<{ answer: string; sources: Array<Record<string, unknown>>; operations: Array<Record<string, unknown>> }>('/ai/chat', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async aiSummarize(documentId: string) {
    return this.request<{ summary: string }>('/ai/summarize', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  async aiExplain(data: { document_id: string; query?: string; page?: number }) {
    return this.request<{ explanation: string; key_points: string[]; related_topics: string[] }>('/ai/explain', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async aiRewrite(data: { document_id: string; text?: string; style?: string; page?: number }) {
    return this.request<{ original: string; rewritten: string; changes: string[] }>('/ai/rewrite', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async aiTranslate(data: { document_id: string; text?: string; target_language: string; page?: number }) {
    return this.request<{ original: string; translated: string; source_language: string }>('/ai/translate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async aiFind(data: { document_id: string; query: string }) {
    return this.request<{ results: Array<{ text: string; page: number; relevance: string }>; summary: string }>('/ai/find', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // PDF Tools
  async compressPdf(data: { document_id: string; quality?: string }) {
    return this.request<{ document_id: string; original_size: number; compressed_size: number; compression_ratio: number; message: string }>('/pdf/compress', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async mergePdfs(data: { document_ids: string[] }) {
    return this.request<{ document_id: string; page_count: number; source_count: number; message: string }>('/pdf/merge', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async splitPdf(data: { document_id: string; pages?: number[] }) {
    return this.request<{ document_ids: string[]; count: number; message: string }>('/pdf/split', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async rotatePdf(data: { document_id: string; pages: number[]; rotation?: number }) {
    return this.request<{ document_id: string; rotated_pages: number; message: string }>('/pdf/rotate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async deletePdfPages(data: { document_id: string; pages: number[] }) {
    return this.request<{ document_id: string; pages_remaining: number; message: string }>('/pdf/delete-pages', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async pdfToImage(data: { document_id: string; dpi?: number }) {
    return this.request<{ images: Array<{ page: number; url: string; width: number; height: number; size: number }>; count: number; message: string }>('/pdf/to-image', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async imageToPdf(files: File[]) {
    const formData = new FormData();
    files.forEach((f) => formData.append('files', f));
    return this.request<{ document_id: string; page_count: number; message: string }>('/pdf/from-image', {
      method: 'POST',
      body: formData,
    });
  }

  // Export
  async exportPdf(data: { document_id: string; shapes?: Array<Record<string, unknown>>; filename?: string }) {
    return this.request<{ document_id: string; version_number: number; page_count: number; file_size: number; shape_count: number; download_url: string; message: string }>('/export/pdf', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // OCR
  async detectScan(documentId: string) {
    return this.request<{ is_scanned: boolean; has_text: boolean; page_count: number; confidence: number; recommendation: string }>('/ocr/detect', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  async processOcr(data: { document_id: string; engine?: string; language?: string }) {
    return this.request<{ document_id: string; status: string; page_count: number; text_pages: Array<{ page: number; text: string; blocks: Array<{ text: string; x: number; y: number; width: number; height: number; confidence: number }> }>; engine_used: string; searchable_pdf_url: string; message: string }>('/ocr/process', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getOcrResult(documentId: string) {
    return this.request<{ text: string; pages: Array<{ page: number; text: string; blocks: Array<Record<string, unknown>> }>; message: string }>(`/ocr/result/${documentId}`);
  }

  async createSearchablePdf(documentId: string) {
    return this.request<{ document_id: string; download_url: string; page_count: number; message: string }>('/ocr/searchable-pdf', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  // Handwriting
  async detectHandwriting(documentId: string) {
    return this.request<{ has_handwriting: boolean; block_count: number; pages_with_handwriting: number[]; message: string }>('/handwriting/detect', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  async analyzeHandwriting(data: { document_id: string; page?: number }) {
    return this.request<{ document_id: string; blocks: Array<{ id: string; page: number; text: string; corrected_text: string; x: number; y: number; width: number; height: number; confidence: number; style: string; is_crossed_out: boolean; has_corrections: boolean }>; page_count: number; total_text: string; engine_used: string; message: string }>('/handwriting/analyze', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async correctHandwriting(data: { document_id: string; blocks: Array<Record<string, unknown>> }) {
    return this.request<{ blocks: Array<Record<string, unknown>>; corrections_summary: string }>('/handwriting/correct', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async replaceHandwriting(data: { document_id: string; block_id?: string; new_text: string; page?: number }) {
    return this.request<{ success: boolean; preview_url: string; message: string }>('/handwriting/replace', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async summarizeHandwriting(documentId: string) {
    return this.request<{ summary: string; word_count: number; key_points: string[] }>('/handwriting/summarize', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  async getHandwritingBlocks(documentId: string) {
    return this.request<{ blocks: Array<Record<string, unknown>>; count: number }>(`/handwriting/blocks/${documentId}`);
  }

  // Forms
  async detectFormFields(documentId: string) {
    return this.request<{ document_id: string; fields: Array<{ id: string; page: number; type: string; label: string; name: string; x: number; y: number; width: number; height: number; required: boolean; options: string[]; value: string; detected_by: string }>; field_count: number; is_form: boolean; detected_by: string }>('/forms/detect', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  async autoFillForm(data: { document_id: string; profile_id?: string; field_values?: Record<string, string> }) {
    return this.request<{ success: boolean; filled_count: number; total_fields: number; download_url: string; message: string }>('/forms/fill', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async suggestFieldMapping(documentId: string) {
    return this.request<{ mappings: Array<{ field_label: string; profile_key: string; confidence: number; field_type: string }>; suggested_profile_fields: string[]; unmapped_labels: string[] }>('/forms/suggest-mapping', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  // Profiles
  async createProfile(data: { name: string; profile_data: Record<string, string> }) {
    return this.request<{ id: string }>('/profiles', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async listProfiles() {
    return this.request<Array<{ id: string; name: string }>>('/profiles');
  }

  async getProfile(profileId: string) {
    return this.request<{ id: string; name: string; profile_data: Record<string, string>; created_at: string }>(`/profiles/${profileId}`);
  }

  async updateProfile(profileId: string, data: { name: string; profile_data: Record<string, string> }) {
    return this.request<{ id: string; name: string; profile_data: Record<string, string>; created_at: string }>(`/profiles/${profileId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  async deleteProfile(profileId: string) {
    return this.request<{ message: string }>(`/profiles/${profileId}`, { method: 'DELETE' });
  }

  // Signatures
  async saveSignature(data: FormData) {
    return this.request<{ id: string }>('/signature', {
      method: 'POST',
      body: data,
    });
  }

  async listSignatures() {
    return this.request<Array<{ id: string; url: string }>>('/signature');
  }

  // Billing
  async getPlans() {
    return this.request<Array<Record<string, unknown>>>('/billing/plans');
  }

  async subscribe(planId: string) {
    return this.request<{ status: string }>('/billing/subscribe', {
      method: 'POST',
      body: JSON.stringify({ plan_id: planId }),
    });
  }

  // AI Credits
  async checkCredits() {
    return this.request<{ remaining: number }>('/credits');
  }

  // ── Watermark Removal ───────────────────────────────────────────────────

  /** Upload an image and detect all watermarks/logos using AI vision */
  async detectWatermarks(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<{
      has_watermarks: boolean;
      watermarks: Array<{
        id: number;
        type: string;
        label: string;
        x: number;
        y: number;
        width: number;
        height: number;
        transparency: number;
        background_complexity: string;
        confidence: number;
      }>;
      image_width: number;
      image_height: number;
      total_watermarks: number;
      message: string;
    }>('/watermark/detect', {
      method: 'POST',
      body: formData,
    });
  }

  /** Remove watermarks from an image */
  async removeWatermarks(
    file: File,
    watermarks: Array<{
      id?: number;
      x: number;
      y: number;
      width: number;
      height: number;
      type?: string;
      transparency?: number;
      background_complexity?: string;
    }>,
    method: string = 'auto'
  ) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('watermarks', JSON.stringify(watermarks));
    formData.append('method', method);
    return this.request<{
      success: boolean;
      image_url: string;
      removed_count: number;
      message: string;
    }>('/watermark/remove', {
      method: 'POST',
      body: formData,
    });
  }

  // ── Image Text Editor (photext-like) ────────────────────────────────────

  /** Upload an image and detect all text regions using AI vision */
  async detectImageText(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    return this.request<{
      has_text: boolean;
      text_regions: Array<{
        region_id: number;
        text: string;
        x: number;
        y: number;
        width: number;
        height: number;
        font_size: string;
        font_style: string;
        font_name: string;
        font_confidence: string;
        text_color: string;
        background_type: string;
        background_description: string;
      }>;
      image_width: number;
      image_height: number;
      total_regions: number;
      message: string;
    }>('/image-text/detect', {
      method: 'POST',
      body: formData,
    });
  }

  /** Edit text in an image: upload original + edits, get back edited image URL */
  async editImageText(file: File, edits: Array<{
    region_id: number;
    x: number;
    y: number;
    width: number;
    height: number;
    old_text: string;
    new_text: string;
    text_color?: string;
    font_family?: string;
  }>) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('edits', JSON.stringify(edits));
    return this.request<{
      success: boolean;
      image_url: string;
      edited_regions: number;
      message: string;
    }>('/image-text/edit', {
      method: 'POST',
      body: formData,
    });
  }

  /** Remove text from specified regions in an image */
  async removeImageText(file: File, regions: Array<{
    x: number;
    y: number;
    width: number;
    height: number;
  }>) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('regions', JSON.stringify(regions));
    return this.request<{
      success: boolean;
      image_url: string;
      removed_regions: number;
      message: string;
    }>('/image-text/remove-text', {
      method: 'POST',
      body: formData,
    });
  }

  // ── Docling Document Conversion ────────────────────────────────────────

  /** Convert a document to clean Markdown using IBM Docling.
   * Supports PDF, DOCX, PPTX, XLSX, images, HTML.
   * Returns LLM-ready Markdown with preserved tables and structure.
   */
  async convertToMarkdown(documentId: string) {
    return this.request<{
      document_id: string;
      markdown: string;
      page_count: number;
      filename: string;
      metadata: { title: string; format: string; pages: number };
      engine_used: string;
      message: string;
    }>('/docling/convert', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, output_format: 'markdown' }),
    });
  }

  /** Convert a document to structured JSON using Docling.
   * Preserves tables, layout, and reading order.
   */
  async convertToJson(documentId: string) {
    return this.request<{
      document_id: string;
      json: Record<string, unknown>;
      markdown: string;
      filename: string;
      engine_used: string;
      message: string;
    }>('/docling/convert-to-json', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, output_format: 'json' }),
    });
  }

  /** Convert a document to HTML using Docling. */
  async convertToHtml(documentId: string) {
    return this.request<{
      document_id: string;
      html: string;
      filename: string;
      engine_used: string;
      message: string;
    }>('/docling/convert-to-html', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, output_format: 'html' }),
    });
  }

  // ── Google Fonts Search ─────────────────────────────────────────────────

  /** Search Google Fonts catalog for a font by name */
  async searchFont(query: string, exact: boolean = false) {
    return this.request<{
      query: string;
      total: number;
      results: Array<{
        family: string;
        category: string;
        variants: string[];
        subsets: string[];
        version: string;
        last_modified: string;
        download_urls: Record<string, string>;
        preview_url: string;
      }>;
      has_api_key: boolean;
      message: string;
    }>('/image-text/font-search', {
      method: 'POST',
      body: JSON.stringify({ query, exact }),
    });
  }

  // ── Inline Text Editor ────────────────────────────────────────────────

  /** Extract text blocks with positions from a PDF */
  async extractTextBlocks(documentId: string, pageNumber?: number) {
    return this.request<{
      page_count: number;
      pages: Array<{
        page_number: number;
        width: number;
        height: number;
        blocks: Array<{
          block_id: string;
          x: number;
          y: number;
          width: number;
          height: number;
          lines: Array<{
            line_id: string;
            x: number;
            y: number;
            width: number;
            height: number;
            spans: Array<{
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
            }>;
          }>;
        }>;
      }>;
    }>('/text-editor/extract-text', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, page_number: pageNumber }),
    });
  }

  /** Extract individual words with positions */
  async extractWords(documentId: string, pageNumber: number) {
    return this.request<{
      words: Array<{
        word_id: string;
        text: string;
        x: number;
        y: number;
        width: number;
        height: number;
        block_no: number;
        line_no: number;
        word_no: number;
      }>;
      count: number;
    }>('/text-editor/extract-words', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, page_number: pageNumber }),
    });
  }

  /** Apply text edits (redact + insert) to a PDF */
  async applyTextEdits(documentId: string, edits: Array<{
    type: 'redact' | 'insert';
    page_number: number;
    x?: number;
    y?: number;
    width?: number;
    height?: number;
    text?: string;
    font?: string;
    size?: number;
    color?: string;
  }>) {
    return this.request<{
      message: string;
      file_url: string;
      page_count: number;
      file_size: number;
    }>('/text-editor/apply-edits', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, edits }),
    });
  }

  /** Find and replace text in a PDF */
  async findAndReplace(documentId: string, findText: string, replaceText: string, pageNumber?: number, caseSensitive: boolean = true) {
    return this.request<{
      replacements: Array<{
        page: number;
        x: number;
        y: number;
        width: number;
        height: number;
        original: string;
        replacement: string;
      }>;
      count: number;
      file_url: string;
    }>('/text-editor/find-replace', {
      method: 'POST',
      body: JSON.stringify({
        document_id: documentId,
        find_text: findText,
        replace_text: replaceText,
        page_number: pageNumber,
        case_sensitive: caseSensitive,
      }),
    });
  }

  /** Apply whiteout to a region */
  async applyWhiteout(documentId: string, pageNumber: number, x: number, y: number, width: number, height: number) {
    return this.request<{
      message: string;
      file_url: string;
      file_size: number;
    }>('/text-editor/whiteout', {
      method: 'POST',
      body: JSON.stringify({
        document_id: documentId,
        page_number: pageNumber,
        x, y, width, height,
      }),
    });
  }

  /** Apply shape annotations to a PDF */
  async applyShapes(documentId: string, shapes: Array<{
    type: string;
    pageNumber: number;
    data: Record<string, unknown>;
  }>) {
    return this.request<{
      message: string;
      file_url: string;
      page_count: number;
      file_size: number;
    }>('/text-editor/apply-shapes', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, shapes }),
    });
  }

  // ── Form Fields ───────────────────────────────────────────────────────

  /** Detect form fields in a PDF */
  async detectFormFields(documentId: string) {
    return this.request<{
      document_id: string;
      fields: Array<{
        field_id: string;
        name: string;
        type: string;
        page_number: number;
        x: number;
        y: number;
        width: number;
        height: number;
        value: string;
        is_readonly: boolean;
        is_required: boolean;
        options?: string[];
      }>;
      field_count: number;
      is_form: boolean;
    }>('/form-fields/detect', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  /** Create a new form field */
  async createFormField(documentId: string, data: {
    page_number: number;
    field_type: string;
    field_name: string;
    x: number;
    y: number;
    width: number;
    height: number;
    options?: string[];
  }) {
    return this.request<{
      message: string;
      file_url: string;
    }>('/form-fields/create', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, ...data }),
    });
  }

  /** Fill form fields with values */
  async fillFormFields(documentId: string, fieldValues: Record<string, string>) {
    return this.request<{
      message: string;
      file_url: string;
      filled_count: number;
      total_fields: number;
    }>('/form-fields/fill', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, field_values: fieldValues }),
    });
  }

  // ── Signatures ────────────────────────────────────────────────────────

  /** Save a signature image */
  async saveSignature(data: FormData) {
    return this.request<{ id: string; url: string }>('/signatures', {
      method: 'POST',
      body: data,
    });
  }

  /** List user's saved signatures */
  async listSignatures() {
    return this.request<Array<{ id: string; url: string }>>('/signatures');
  }

  // ── Links ─────────────────────────────────────────────────────────────

  /** Detect all links in a PDF */
  async detectLinks(documentId: string) {
    return this.request<{
      document_id: string;
      links: Array<{
        link_id: string;
        type: string;
        url: string;
        page_number: number;
        x: number;
        y: number;
        width: number;
        height: number;
        title: string;
      }>;
      link_count: number;
    }>('/links/detect', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId }),
    });
  }

  /** Add a link to a PDF */
  async addLink(documentId: string, data: {
    page_number: number;
    x: number;
    y: number;
    width: number;
    height: number;
    link_type: string;
    url: string;
    title?: string;
  }) {
    return this.request<{
      message: string;
      file_url: string;
    }>('/links/add', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, ...data }),
    });
  }

  /** Update an existing link */
  async updateLink(documentId: string, data: {
    page_number: number;
    x: number;
    y: number;
    width: number;
    height: number;
    link_type: string;
    url: string;
    title?: string;
  }) {
    return this.request<{
      message: string;
      file_url: string;
    }>('/links/update', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, ...data }),
    });
  }

  /** Delete a link at a position */
  async deleteLink(documentId: string, pageNumber: number, x: number, y: number) {
    return this.request<{
      message: string;
      deleted: boolean;
      file_url: string;
    }>('/links/delete', {
      method: 'POST',
      body: JSON.stringify({ document_id: documentId, page_number: pageNumber, x, y }),
    });
  }
}

export const api = new ApiClient(API_BASE);
