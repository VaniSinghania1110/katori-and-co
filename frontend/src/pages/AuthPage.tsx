import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ChefHat, Loader2, Lock, Mail, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function AuthPage({ initialMode = 'login' }: { initialMode?: 'login' | 'signup' }) {
  const { login, signup } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = (location.state as { from?: string } | null)?.from || '/cookbook';

  const [mode, setMode] = useState<'login' | 'signup'>(initialMode);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === 'signup') {
        await signup(name, email, password);
      } else {
        await login(email, password);
      }
      navigate(redirectTo);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-6 sm:py-10 animate-fade-in">
      <div className="rounded-[28px] border-2 border-[#E4D5BC] bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-col items-center text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#C24D2C] text-[#FFF9EF] shadow-sm">
            <ChefHat className="h-6 w-6" />
          </span>
          <h1 className="mt-3 font-serif text-2xl font-bold text-[#2B2118]">
            {mode === 'signup' ? 'Apni Recipe Book Banao' : 'Welcome back to Katori & Co.'}
          </h1>
          <p className="mt-1 text-sm text-[#6B5B4B]">
            {mode === 'signup'
              ? 'Sign up so every family recipe stays saved privately to your account.'
              : 'Log in to open your personal saved recipe book.'}
          </p>
        </div>

        {/* Switch Tabs */}
        <div className="mt-6 grid grid-cols-2 rounded-xl bg-[#F4EDE0] p-1">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`rounded-lg py-2 text-sm font-semibold transition ${
              mode === 'login' ? 'bg-white text-[#2B2118] shadow-sm' : 'text-[#6B5B4B]'
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('signup');
              setError(null);
            }}
            className={`rounded-lg py-2 text-sm font-semibold transition ${
              mode === 'signup' ? 'bg-white text-[#2B2118] shadow-sm' : 'text-[#6B5B4B]'
            }`}
          >
            Sign up
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {mode === 'signup' && (
            <div>
              <label htmlFor="auth-name" className="block text-xs font-semibold text-[#5C4A3A]">
                Your Name
              </label>
              <div className="relative mt-1">
                <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8570]" />
                <input
                  id="auth-name"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Vani Singhania"
                  className="w-full rounded-xl border border-[#DECDB3] bg-[#FBF6EC] py-2.5 pl-9 pr-3 text-sm text-[#2B2118] focus:border-[#C24D2C] focus:bg-white focus:outline-none"
                />
              </div>
            </div>
          )}

          <div>
            <label htmlFor="auth-email" className="block text-xs font-semibold text-[#5C4A3A]">
              Email Address
            </label>
            <div className="relative mt-1">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8570]" />
              <input
                id="auth-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-xl border border-[#DECDB3] bg-[#FBF6EC] py-2.5 pl-9 pr-3 text-sm text-[#2B2118] focus:border-[#C24D2C] focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="auth-password" className="block text-xs font-semibold text-[#5C4A3A]">
              Password
            </label>
            <div className="relative mt-1">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8570]" />
              <input
                id="auth-password"
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 6 characters"
                className="w-full rounded-xl border border-[#DECDB3] bg-[#FBF6EC] py-2.5 pl-9 pr-3 text-sm text-[#2B2118] focus:border-[#C24D2C] focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-[#E4A6A6] bg-[#FDECEC] px-3.5 py-2.5 text-xs font-medium text-[#7A2424]"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-[#C24D2C] px-5 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-[#9C381C] disabled:opacity-60"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {mode === 'signup' ? 'Create My Recipe Book' : 'Login'}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-[#7A6652]">
          Stored securely in your <strong>Katori &amp; Co.</strong> cookbook.{' '}
          <Link to="/" className="font-semibold text-[#C24D2C] hover:underline">
            Back to Home
          </Link>
        </p>
      </div>
    </div>
  );
}
