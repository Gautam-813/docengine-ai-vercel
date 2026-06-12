'use client';

import { useState, FormEvent, useEffect, Suspense } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/contexts/AuthContext';
import { Button, Input } from '@/components/ui';

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  // Show message if redirected due to expired session
  const expiredReason = searchParams.get('reason');
  const [sessionMessage, setSessionMessage] = useState('');

  useEffect(() => {
    if (expiredReason === 'session_expired') {
      setSessionMessage('Your session has expired. Please sign in again to continue.');
    }
  }, [expiredReason]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setSessionMessage('');
    setLoading(true);
    try {
      await login(email, password);
      router.push('/dashboard');
    } catch (err: unknown) {
      const apiError = err as { message?: string };
      setError(apiError?.message || 'Login failed. Please check your credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full max-w-sm space-y-8">
      <div className="text-center">
        <h1 className="text-2xl font-bold text-slate-900">Welcome back</h1>
        <p className="text-sm text-slate-500 mt-1">Sign in to your account</p>
      </div>
      <form className="space-y-4" onSubmit={handleSubmit}>
        {(sessionMessage || error) && (
          <div className={`text-sm px-4 py-3 rounded-lg ${
            sessionMessage && !error
              ? 'bg-amber-50 border border-amber-200 text-amber-700'
              : 'bg-red-50 border border-red-200 text-red-700'
          }`}>
            {error || sessionMessage}
          </div>
        )}
        <Input
          label="Email"
          type="email"
          required
          id="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />
        <Input
          label="Password"
          type="password"
          required
          id="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="••••••••"
        />
        <Button type="submit" loading={loading} className="w-full">
          Sign In
        </Button>
      </form>
      <p className="text-center text-sm text-slate-500">
        Don&apos;t have an account?{' '}
        <Link href="/auth/register" className="text-primary-600 hover:text-primary-700 font-medium">
          Sign up
        </Link>
      </p>
    </div>
  );
}

export default function LoginPage() {
  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-50 px-4">
      <Suspense fallback={
        <div className="w-full max-w-sm text-center">
          <div className="animate-pulse text-slate-400">Loading...</div>
        </div>
      }>
        <LoginForm />
      </Suspense>
    </main>
  );
}
