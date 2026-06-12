import Link from 'next/link';

export default function HomePage() {
  return (
    <main className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-primary-600 rounded-lg flex items-center justify-center">
              <span className="text-white font-bold text-sm">D</span>
            </div>
            <span className="font-semibold text-lg text-slate-900">DocEngine AI</span>
          </div>
          <div className="flex items-center gap-4">
            <Link
              href="/auth/login"
              className="text-sm text-slate-600 hover:text-slate-900 transition-colors"
            >
              Sign In
            </Link>
            <Link
              href="/auth/register"
              className="text-sm bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 transition-colors"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="flex-1 flex items-center justify-center px-4">
        <div className="max-w-3xl text-center space-y-6">
          <h1 className="text-5xl font-bold text-slate-900 tracking-tight">
            Intelligent Document
            <span className="text-primary-600"> Workspace</span>
          </h1>
          <p className="text-xl text-slate-500 max-w-2xl mx-auto">
            Edit, understand, convert, and automate documents using AI. 
            Upload any document and tell AI what you need.
          </p>
          <div className="flex items-center justify-center gap-4 pt-4">
            <Link
              href="/auth/register"
              className="bg-primary-600 text-white px-8 py-3 rounded-lg font-medium hover:bg-primary-700 transition-colors"
            >
              Start Free
            </Link>
            <Link
              href="#features"
              className="border border-slate-300 text-slate-700 px-8 py-3 rounded-lg font-medium hover:bg-slate-50 transition-colors"
            >
              Learn More
            </Link>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-slate-200 bg-white py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-bold text-slate-900">Everything You Need</h2>
            <p className="text-slate-500 mt-2">Professional document tools powered by AI</p>
          </div>
          <div className="grid md:grid-cols-3 gap-8">
            {[
              {
                title: 'PDF Editor',
                description: 'Edit text, add images, sign documents, annotate pages - all with a professional editor.',
              },
              {
                title: 'AI Assistant',
                description: 'Chat with documents, summarize, rewrite, translate, or modify content using natural language.',
              },
              {
                title: 'Smart OCR',
                description: 'Convert scanned documents and images into editable, searchable text with AI-powered OCR.',
              },
              {
                title: 'Handwriting AI',
                description: 'Read, convert, and edit handwritten content with advanced recognition technology.',
              },
              {
                title: 'PDF Tools',
                description: 'Compress, merge, split, rotate, and convert documents with powerful utilities.',
              },
              {
                title: 'Smart Forms',
                description: 'Auto-detect form fields and fill them instantly using saved profiles.',
              },
            ].map((feature) => (
              <div
                key={feature.title}
                className="p-6 rounded-xl border border-slate-200 hover:border-primary-200 hover:shadow-sm transition-all"
              >
                <h3 className="font-semibold text-lg text-slate-900 mb-2">{feature.title}</h3>
                <p className="text-slate-500 text-sm leading-relaxed">{feature.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 py-8">
        <div className="max-w-7xl mx-auto px-4 text-center text-sm text-slate-400">
          DocEngine AI — Intelligent Document Workspace
        </div>
      </footer>
    </main>
  );
}
