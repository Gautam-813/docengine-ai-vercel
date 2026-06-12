'use client';

import { useState, useCallback, useRef, useEffect } from 'react';
import { api } from '@/services/api';
import { Spinner, Modal } from '@/components/ui';

interface ChatMessage {
  role: 'user' | 'ai';
  content: string;
  type?: 'chat' | 'summary' | 'explain' | 'rewrite' | 'translate' | 'find' | 'command';
  metadata?: Record<string, unknown>;
}

interface AiAssistantPanelProps {
  documentId: string;
  onApplyOperations?: (operations: Array<Record<string, unknown>>) => void;
}

const languages = [
  'Spanish', 'French', 'German', 'Italian', 'Portuguese',
  'Chinese', 'Japanese', 'Korean', 'Arabic', 'Russian',
  'Dutch', 'Polish', 'Turkish', 'Vietnamese', 'Hindi',
];

const rewriteStyles = [
  { value: 'professional', label: 'Professional', icon: '🎯' },
  { value: 'simple', label: 'Simple', icon: '🔤' },
  { value: 'academic', label: 'Academic', icon: '📚' },
  { value: 'concise', label: 'Concise', icon: '✂️' },
  { value: 'creative', label: 'Creative', icon: '🎨' },
];

// Fallback responses when API is not available (no keys configured)
function getFallbackResponse(type: string): string {
  const responses: Record<string, string> = {
    summarize: "I'd be happy to summarize this document! To enable AI features, please configure your OpenAI or Anthropic API key in the backend settings. Once configured, I can provide a detailed summary with key points.",
    explain: "I can explain this document's content in detail once AI is configured. Please add your OpenAI or Anthropic API key to the backend settings, and I'll break down the key concepts and provide insights.",
    rewrite: "I'd love to help rewrite this content in a different style! Please configure an AI provider (OpenAI or Anthropic) in the backend to enable this feature.",
    translate: "Translation is ready to use! Please set up your OpenAI or Anthropic API key in the backend, and I'll translate this document into any language you choose.",
    find: "I can search through your document for specific information. Configure an AI provider in the backend settings to get started.",
    chat: "Hello! I'm your AI document assistant. To get started, please configure your OpenAI or Anthropic API key in the backend settings. Once set up, I can help you:\n\n• Summarize this document\n• Explain content in detail\n• Rewrite text in different styles\n• Translate to other languages\n• Find specific information\n• Answer questions about the document",
  };
  return responses[type] || "AI features require an API key. Configure OpenAI or Anthropic in the backend settings.";
}

export function AiAssistantPanel({ documentId, onApplyOperations }: AiAssistantPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'chat' | 'tools'>('chat');
  const [showDetailedResult, setShowDetailedResult] = useState<ChatMessage | null>(null);

  // Rewrite state
  const [rewriteText, setRewriteText] = useState('');
  const [rewriteStyle, setRewriteStyle] = useState('professional');
  const [showRewriteInput, setShowRewriteInput] = useState(false);

  // Translate state
  const [targetLanguage, setTargetLanguage] = useState('Spanish');
  const [showLanguagePicker, setShowLanguagePicker] = useState(false);

  // Find state
  const [findQuery, setFindQuery] = useState('');
  const [showFindInput, setShowFindInput] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const addMessage = useCallback((msg: ChatMessage) => {
    setMessages((prev) => [...prev, msg]);
  }, []);

  const addAiMessage = useCallback((content: string, type: ChatMessage['type'] = 'chat', metadata?: Record<string, unknown>) => {
    addMessage({ role: 'ai', content, type, metadata });
  }, [addMessage]);

  const handleSendMessage = useCallback(async () => {
    if (!input.trim() || loading) return;
    const text = input.trim();
    setInput('');
    addMessage({ role: 'user', content: text });
    setLoading(true);

    try {
      const res = await api.aiChat({ document_id: documentId, message: text });
      addAiMessage(res.answer || 'No response', 'chat', {
        hasOperations: (res.operations?.length || 0) > 0,
        operations: res.operations,
      });

      if (res.operations?.length && onApplyOperations) {
        onApplyOperations(res.operations);
      }
    } catch {
      addAiMessage(getFallbackResponse('chat'), 'chat');
    } finally {
      setLoading(false);
    }
  }, [input, loading, documentId, addMessage, addAiMessage, onApplyOperations]);

  const handleSummarize = useCallback(async () => {
    setLoading(true);
    addMessage({ role: 'user', content: '📋 Summarize this document' });

    try {
      const res = await api.aiSummarize(documentId);
      addAiMessage(res.summary, 'summary');
    } catch {
      addAiMessage(getFallbackResponse('summarize'), 'summary');
    } finally {
      setLoading(false);
    }
  }, [documentId, addMessage, addAiMessage]);

  const handleExplain = useCallback(async () => {
    setLoading(true);
    addMessage({ role: 'user', content: '🔍 Explain this document' });

    try {
      const res = await api.aiExplain({ document_id: documentId });
      const formattedContent = [
        `## 📖 Explanation\n\n${res.explanation}`,
        res.key_points?.length ? `\n## 🔑 Key Points\n\n${res.key_points.map((p: string) => `• ${p}`).join('\n')}` : '',
        res.related_topics?.length ? `\n## 🔗 Related Topics\n\n${res.related_topics.map((t: string) => `• ${t}`).join('\n')}` : '',
      ].filter(Boolean).join('\n');

      addAiMessage(formattedContent, 'explain', {
        key_points: res.key_points,
        related_topics: res.related_topics,
      });
    } catch {
      addAiMessage(getFallbackResponse('explain'), 'explain');
    } finally {
      setLoading(false);
    }
  }, [documentId, addMessage, addAiMessage]);

  const handleRewrite = useCallback(async () => {
    if (!rewriteText.trim()) return;
    setShowRewriteInput(false);
    setLoading(true);
    addMessage({ role: 'user', content: `✍️ Rewrite in "${rewriteStyle}" style` });

    try {
      const res = await api.aiRewrite({
        document_id: documentId,
        text: rewriteText,
        style: rewriteStyle,
      });

      const changesText = res.changes?.length
        ? `\n\n## 📝 Changes Made\n\n${res.changes.map((c: string) => `• ${c}`).join('\n')}`
        : '';

      const content = [
        `## ✍️ Rewritten (${rewriteStyle} style)\n\n${res.rewritten}`,
        changesText,
      ].join('');

      addAiMessage(content, 'rewrite', {
        original: res.original,
        rewritten: res.rewritten,
        changes: res.changes,
        style: rewriteStyle,
      });
    } catch {
      addAiMessage(getFallbackResponse('rewrite'), 'rewrite');
    } finally {
      setRewriteText('');
      setLoading(false);
    }
  }, [rewriteText, rewriteStyle, documentId, addMessage, addAiMessage]);

  const handleTranslate = useCallback(async () => {
    setShowLanguagePicker(false);
    setLoading(true);
    addMessage({ role: 'user', content: `🌐 Translate to ${targetLanguage}` });

    try {
      const res = await api.aiTranslate({
        document_id: documentId,
        target_language: targetLanguage,
      });

      const content = [
        `## 🌐 Translation (${targetLanguage})\n\n${res.translated}`,
        res.source_language ? `\n\n*Detected source language: ${res.source_language}*` : '',
      ].join('');

      addAiMessage(content, 'translate', {
        original: res.original,
        translated: res.translated,
        source_language: res.source_language,
        target_language: targetLanguage,
      });
    } catch {
      addAiMessage(getFallbackResponse('translate'), 'translate');
    } finally {
      setLoading(false);
    }
  }, [targetLanguage, documentId, addMessage, addAiMessage]);

  const handleFind = useCallback(async () => {
    if (!findQuery.trim()) return;
    setShowFindInput(false);
    setLoading(true);
    addMessage({ role: 'user', content: `🔎 Find: "${findQuery}"` });

    try {
      const res = await api.aiFind({ document_id: documentId, query: findQuery });

      const resultsText = res.results?.length
        ? `\n\n## 📄 Found ${res.results.length} result(s)\n\n${res.results.map((r: { text: string; page: number; relevance: string }, i: number) => (
          `**Result ${i + 1}** (Page ${r.page})\n> ${r.text}\n\n*${r.relevance}*`
        )).join('\n\n---\n\n')}`
        : '\n\n*No specific results found.*';

      const content = [
        `## 🔎 Search Results: "${findQuery}"`,
        res.summary ? `\n\n${res.summary}` : '',
        resultsText,
      ].join('');

      addAiMessage(content, 'find', {
        query: findQuery,
        results: res.results,
        summary: res.summary,
      });
    } catch {
      addAiMessage(getFallbackResponse('find'), 'find');
    } finally {
      setFindQuery('');
      setLoading(false);
    }
  }, [findQuery, documentId, addMessage, addAiMessage]);

  // Quick action handler
  const handleQuickAction = useCallback((action: string) => {
    switch (action) {
      case 'summarize':
        handleSummarize();
        break;
      case 'explain':
        handleExplain();
        break;
      case 'rewrite':
        setShowRewriteInput(true);
        break;
      case 'translate':
        setShowLanguagePicker(true);
        break;
      case 'find':
        setShowFindInput(true);
        break;
    }
  }, [handleSummarize, handleExplain]);

  return (
    <div className="h-full flex flex-col">
      {/* Tab header */}
      <div className="flex border-b border-slate-200">
        <button
          onClick={() => setActiveTab('chat')}
          className={`flex-1 py-2.5 text-xs font-medium transition-colors relative ${
            activeTab === 'chat' ? 'text-primary-600' : 'text-slate-500 hover:text-slate-700'
          }`}
        >
          Chat
          {activeTab === 'chat' && (
            <div className="absolute bottom-0 left-4 right-4 h-0.5 bg-primary-500 rounded-full" />
          )}
        </button>
        <button
          onClick={() => setActiveTab('tools')}
          className={`flex-1 py-2.5 text-xs font-medium transition-colors relative ${
            activeTab === 'tools' ? 'text-primary-600' : 'text-slate-500 hover:text-slate-700'
          }`}
        >
          Tools
          {activeTab === 'tools' && (
            <div className="absolute bottom-0 left-4 right-4 h-0.5 bg-primary-500 rounded-full" />
          )}
        </button>
      </div>

      {activeTab === 'tools' ? (
        /* ── Tools Tab ── */
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          <p className="text-xs text-slate-500 mb-3 px-1">AI-powered document actions</p>

          <button
            onClick={() => handleQuickAction('summarize')}
            disabled={loading}
            className="w-full flex items-center gap-3 p-3 rounded-lg border border-slate-200 hover:border-primary-300 hover:bg-primary-50/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
          >
            <div className="w-9 h-9 bg-blue-50 rounded-lg flex items-center justify-center flex-shrink-0 group-hover:bg-blue-100 transition-colors">
              <span className="text-lg">📋</span>
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-slate-900">Summarize</p>
              <p className="text-xs text-slate-500">Get a concise summary of the document</p>
            </div>
          </button>

          <button
            onClick={() => handleQuickAction('explain')}
            disabled={loading}
            className="w-full flex items-center gap-3 p-3 rounded-lg border border-slate-200 hover:border-primary-300 hover:bg-primary-50/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
          >
            <div className="w-9 h-9 bg-purple-50 rounded-lg flex items-center justify-center flex-shrink-0 group-hover:bg-purple-100 transition-colors">
              <span className="text-lg">🔍</span>
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-slate-900">Explain</p>
              <p className="text-xs text-slate-500">Break down concepts and key ideas</p>
            </div>
          </button>

          <button
            onClick={() => handleQuickAction('rewrite')}
            disabled={loading}
            className="w-full flex items-center gap-3 p-3 rounded-lg border border-slate-200 hover:border-primary-300 hover:bg-primary-50/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
          >
            <div className="w-9 h-9 bg-green-50 rounded-lg flex items-center justify-center flex-shrink-0 group-hover:bg-green-100 transition-colors">
              <span className="text-lg">✍️</span>
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-slate-900">Rewrite</p>
              <p className="text-xs text-slate-500">Change tone and style of content</p>
            </div>
          </button>

          <button
            onClick={() => handleQuickAction('translate')}
            disabled={loading}
            className="w-full flex items-center gap-3 p-3 rounded-lg border border-slate-200 hover:border-primary-300 hover:bg-primary-50/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
          >
            <div className="w-9 h-9 bg-amber-50 rounded-lg flex items-center justify-center flex-shrink-0 group-hover:bg-amber-100 transition-colors">
              <span className="text-lg">🌐</span>
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-slate-900">Translate</p>
              <p className="text-xs text-slate-500">Convert to another language</p>
            </div>
          </button>

          <button
            onClick={() => handleQuickAction('find')}
            disabled={loading}
            className="w-full flex items-center gap-3 p-3 rounded-lg border border-slate-200 hover:border-primary-300 hover:bg-primary-50/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
          >
            <div className="w-9 h-9 bg-rose-50 rounded-lg flex items-center justify-center flex-shrink-0 group-hover:bg-rose-100 transition-colors">
              <span className="text-lg">🔎</span>
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-slate-900">Find</p>
              <p className="text-xs text-slate-500">Search for specific information</p>
            </div>
          </button>

          {/* Rewrite input inline */}
          {showRewriteInput && (
            <div className="mt-3 p-3 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
              <p className="text-xs font-medium text-slate-700">✍️ Rewrite text</p>
              <textarea
                value={rewriteText}
                onChange={(e) => setRewriteText(e.target.value)}
                placeholder="Paste text to rewrite, or leave empty to rewrite the whole document..."
                rows={3}
                className="w-full px-2.5 py-2 border border-slate-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent resize-none"
              />
              <div className="flex flex-wrap gap-1.5">
                {rewriteStyles.map((style) => (
                  <button
                    key={style.value}
                    onClick={() => setRewriteStyle(style.value)}
                    className={`px-2 py-1 text-xs rounded-md border transition-all ${
                      rewriteStyle === style.value
                        ? 'border-primary-400 bg-primary-50 text-primary-700'
                        : 'border-slate-200 text-slate-600 hover:border-slate-300'
                    }`}
                  >
                    {style.icon} {style.label}
                  </button>
                ))}
              </div>
              <div className="flex gap-2">
                <button
                  onClick={handleRewrite}
                  disabled={loading}
                  className="flex-1 py-1.5 bg-primary-600 text-white text-xs font-medium rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50"
                >
                  {loading ? 'Rewriting...' : 'Apply Rewrite'}
                </button>
                <button
                  onClick={() => setShowRewriteInput(false)}
                  className="py-1.5 px-3 text-xs text-slate-500 hover:text-slate-700"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {/* Language picker */}
          {showLanguagePicker && (
            <div className="mt-3 p-3 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
              <p className="text-xs font-medium text-slate-700">🌐 Translate to</p>
              <div className="grid grid-cols-2 gap-1.5 max-h-40 overflow-y-auto">
                {languages.map((lang) => (
                  <button
                    key={lang}
                    onClick={() => {
                      setTargetLanguage(lang);
                      handleTranslate();
                    }}
                    disabled={loading}
                    className="px-2.5 py-1.5 text-xs rounded-md border border-slate-200 text-slate-700 hover:border-primary-300 hover:bg-primary-50 transition-all disabled:opacity-50 text-left"
                  >
                    {lang}
                  </button>
                ))}
              </div>
              <button
                onClick={() => setShowLanguagePicker(false)}
                className="text-xs text-slate-500 hover:text-slate-700"
              >
                Cancel
              </button>
            </div>
          )}

          {/* Find input inline */}
          {showFindInput && (
            <div className="mt-3 p-3 bg-slate-50 rounded-lg border border-slate-200 space-y-2">
              <p className="text-xs font-medium text-slate-700">🔎 Find in document</p>
              <input
                type="text"
                value={findQuery}
                onChange={(e) => setFindQuery(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') handleFind(); }}
                placeholder="What are you looking for?"
                className="w-full px-2.5 py-2 border border-slate-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
                autoFocus
              />
              <div className="flex gap-2">
                <button
                  onClick={handleFind}
                  disabled={loading || !findQuery.trim()}
                  className="flex-1 py-1.5 bg-primary-600 text-white text-xs font-medium rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50"
                >
                  {loading ? 'Searching...' : 'Search'}
                </button>
                <button
                  onClick={() => setShowFindInput(false)}
                  className="py-1.5 px-3 text-xs text-slate-500 hover:text-slate-700"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {/* Loading state in tools */}
          {loading && (
            <div className="flex items-center justify-center py-4 text-xs text-slate-400">
              <Spinner size="sm" />
              <span className="ml-2">Processing...</span>
            </div>
          )}
        </div>
      ) : (
        /* ── Chat Tab ── */
        <>
          {/* Messages area */}
          <div className="flex-1 overflow-y-auto p-3 space-y-3">
            {messages.length === 0 ? (
              <div className="text-center py-8">
                <div className="w-12 h-12 bg-primary-50 rounded-xl flex items-center justify-center mx-auto mb-3">
                  <svg className="w-6 h-6 text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M13 10V3L4 14h7v7l9-11h-7z" />
                  </svg>
                </div>
                <p className="text-sm font-medium text-slate-700 mb-1">AI Document Assistant</p>
                <p className="text-xs text-slate-500">Ask questions or use the Tools tab for actions</p>

                {/* Quick chat suggestions */}
                <div className="mt-4 space-y-1.5 max-w-xs mx-auto">
                  {['Summarize this document', 'Explain the main concepts', 'What are the key findings?', 'Create a list of action items'].map((suggestion) => (
                    <button
                      key={suggestion}
                      onClick={() => {
                        setInput(suggestion);
                      }}
                      className="w-full px-3 py-2 text-xs text-slate-600 bg-slate-50 rounded-lg border border-slate-200 hover:border-primary-300 hover:bg-primary-50/50 transition-all text-left"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg, i) => (
                <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div
                    className={`max-w-[90%] rounded-lg text-sm ${
                      msg.role === 'user'
                        ? 'bg-primary-600 text-white px-3 py-2'
                        : msg.type && msg.type !== 'chat'
                          ? 'bg-white border border-slate-200 p-3 cursor-pointer hover:border-primary-300 transition-colors'
                          : 'bg-slate-100 text-slate-900 px-3 py-2'
                    }`}
                    onClick={() => {
                      if (msg.role === 'ai' && msg.type && msg.type !== 'chat') {
                        setShowDetailedResult(msg);
                      }
                    }}
                  >
                    {/* Message type badge */}
                    {msg.role === 'ai' && msg.type && msg.type !== 'chat' && (
                      <div className="flex items-center gap-1.5 mb-1.5">
                        <span className="text-xs">
                          {msg.type === 'summary' ? '📋' : msg.type === 'explain' ? '🔍' : msg.type === 'rewrite' ? '✍️' : msg.type === 'translate' ? '🌐' : msg.type === 'find' ? '🔎' : msg.type === 'command' ? '⚡' : ''}
                        </span>
                        <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                          {msg.type}
                        </span>
                        <svg className="w-3 h-3 ml-auto text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                        </svg>
                      </div>
                    )}
                    <div className={`whitespace-pre-wrap break-words ${msg.role === 'ai' && msg.type && msg.type !== 'chat' ? 'text-xs text-slate-700 line-clamp-6' : ''}`}>
                      {msg.content}
                    </div>
                    {msg.role === 'ai' && msg.type && msg.type !== 'chat' && (
                      <div className="mt-2 text-xs text-primary-600 font-medium">
                        Click to expand →
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}

            {loading && (
              <div className="flex justify-start">
                <div className="bg-slate-100 rounded-lg px-3 py-2">
                  <div className="flex items-center gap-2">
                    <Spinner size="sm" />
                    <span className="text-xs text-slate-500">Thinking...</span>
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Chat input */}
          <div className="p-3 border-t border-slate-200">
            <div className="flex gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask AI something..."
                className="flex-1 px-3 py-2 border border-slate-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
                onKeyDown={(e) => { if (e.key === 'Enter') handleSendMessage(); }}
                disabled={loading}
              />
              <button
                onClick={handleSendMessage}
                disabled={loading || !input.trim()}
                className="bg-primary-600 text-white p-2 rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19V5m0 0l-7 7m7-7l7 7" />
                </svg>
              </button>
            </div>
          </div>
        </>
      )}

      {/* Detailed result modal */}
      <Modal open={showDetailedResult !== null} onClose={() => setShowDetailedResult(null)} title="" size="lg">
        {showDetailedResult && (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <span className="text-xl">
                {showDetailedResult.type === 'summary' ? '📋' : showDetailedResult.type === 'explain' ? '🔍' : showDetailedResult.type === 'rewrite' ? '✍️' : showDetailedResult.type === 'translate' ? '🌐' : showDetailedResult.type === 'find' ? '🔎' : '💬'}
              </span>
              <span className="text-lg font-semibold text-slate-900 capitalize">{showDetailedResult.type} Result</span>
            </div>
            <div className="prose prose-sm max-w-none">
              <div className="whitespace-pre-wrap text-sm text-slate-700 leading-relaxed">
                {showDetailedResult.content}
              </div>
            </div>
            {showDetailedResult.type === 'rewrite' && showDetailedResult.metadata?.rewritten && (
              <div className="p-3 bg-green-50 rounded-lg border border-green-200">
                <p className="text-xs font-medium text-green-700 mb-1">✓ Rewrite complete</p>
                <p className="text-xs text-green-600">
                  {showDetailedResult.metadata.changes && (showDetailedResult.metadata.changes as string[]).length > 0
                    ? (showDetailedResult.metadata.changes as string[]).length + ' changes made'
                    : 'Text rewritten successfully'}
                </p>
              </div>
            )}
            {showDetailedResult.type === 'find' && showDetailedResult.metadata?.results && (
              <div className="p-3 bg-blue-50 rounded-lg border border-blue-200">
                <p className="text-xs font-medium text-blue-700">
                  Found {(showDetailedResult.metadata.results as Array<Record<string, unknown>>).length} result(s)
                </p>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
