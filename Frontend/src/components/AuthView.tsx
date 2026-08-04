import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { ArrowLeft, Eye, EyeOff, Globe2 } from 'lucide-react';
import { loginUser, registerUser } from '../lib/api';

export function AuthView({ onAuthed, onBack }: { onAuthed: () => void; onBack: () => void }) {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      if (isLogin) {
        await loginUser(email, password);
        onAuthed();
      } else {
        if (password !== confirmPassword) {
          throw new Error("Passwords do not match");
        }
        await registerUser(email, password);
        onAuthed();
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 w-full h-full flex bg-aya-base">
      
      {/* ── Left Side: Visual/Branding (Hidden on mobile) ── */}
      <div className="hidden lg:flex w-1/2 relative flex-col justify-center items-start overflow-hidden border-r border-aya-border">
        {/* Background Video */}
        <div className="absolute inset-0 z-0">
          <video
            autoPlay
            loop
            muted
            playsInline
            className="w-full h-full object-cover opacity-60 dark:opacity-40"
            src="https://assets.mixkit.co/videos/preview/mixkit-abstract-technology-network-connections-loop-27361-large.mp4"
          />
          {/* Gradient overlay */}
          <div className="absolute inset-0 bg-gradient-to-br from-aya-base/80 via-aya-base/40 to-transparent" />
          <div className="absolute inset-0 bg-gradient-to-t from-aya-base/60 via-transparent to-aya-base/30" />
        </div>

        {/* Content — vertically centered */}
        <div className="relative z-10 flex flex-col justify-between h-full px-12 py-10 w-full">
          {/* Top: Back button */}
          <button 
            onClick={onBack}
            className="p-3 -ml-3 rounded-full hover:bg-aya-surface/60 transition-colors text-aya-text-muted hover:text-aya-text w-max flex items-center gap-2 backdrop-blur-sm"
          >
            <ArrowLeft className="w-5 h-5" />
            <span className="text-sm font-medium">Back to Home</span>
          </button>

          {/* Center: Brand/Hero text */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.2 }}
            className="flex-1 flex flex-col justify-center py-12"
          >
            <div className="w-14 h-14 mb-8 rounded-2xl bg-gradient-to-br from-brand-purple to-brand-pink flex items-center justify-center shadow-xl shadow-brand-purple/30">
              <Globe2 className="w-7 h-7 text-white" />
            </div>
            <h2 className="text-5xl xl:text-6xl font-display font-semibold tracking-tight text-aya-text leading-[1.05] mb-6">
              Translation<br/>without<br/>borders.
            </h2>
            <p className="text-base text-aya-text-muted max-w-sm leading-relaxed">
              Experience the world's most advanced multilingual model, designed for deep localization across 101 global languages.
            </p>

            {/* Feature pills */}
            <div className="flex flex-wrap gap-2 mt-8">
              {['101 Languages', 'Cohere Aya', 'Real-time', 'History'].map(tag => (
                <span key={tag} className="px-3 py-1 text-xs font-semibold rounded-full border border-aya-border/60 bg-aya-surface/40 backdrop-blur-sm text-aya-text-muted">
                  {tag}
                </span>
              ))}
            </div>
          </motion.div>

          {/* Bottom: subtle footer */}
          <p className="text-xs text-aya-text-muted/40 font-medium tracking-wide">
            © 2025 Aya Translate
          </p>
        </div>
      </div>

      {/* ── Right Side: Auth Form ── */}
      <div className="w-full lg:w-1/2 flex flex-col relative bg-aya-base">
        
        {/* Mobile Back Button */}
        <div className="lg:hidden p-6 absolute top-0 left-0 w-full z-20">
          <button 
            onClick={onBack}
            className="p-2 -ml-2 rounded-full bg-aya-surface/80 backdrop-blur border border-aya-border text-aya-text-muted hover:text-aya-text flex items-center justify-center w-10 h-10"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 flex items-center justify-center p-8 sm:p-14 pt-24 lg:pt-8">
          <motion.div 
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
            className="w-full max-w-[420px]"
          >
            <div className="mb-10 text-center lg:text-left">
              <h1 className="text-3xl font-display font-bold tracking-tight mb-2">
                {isLogin ? 'Welcome back' : 'Create an account'}
              </h1>
              <p className="text-aya-text-muted text-sm">
                {isLogin ? 'Enter your details to access your workspace.' : 'Sign up to start translating immediately.'}
              </p>
            </div>

            {error && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                className="mb-6 p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-500 text-sm font-medium flex items-center justify-center text-center"
              >
                {error}
              </motion.div>
            )}

            <form onSubmit={handleSubmit} className="space-y-5">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-aya-text-muted uppercase tracking-wider px-1">
                  Email Address
                </label>
                <div className="relative">
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full bg-aya-surface border border-aya-border rounded-xl px-4 py-3.5 text-aya-text placeholder:text-aya-text-muted/50 focus:border-brand-purple/50 focus:ring-1 focus:ring-brand-purple/50 outline-none transition-all font-medium text-[15px]"
                    placeholder="[email-redacted]"
                    required
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-aya-text-muted uppercase tracking-wider px-1">
                  Password
                </label>
                <div className="relative group">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full bg-aya-surface border border-aya-border rounded-xl pl-4 pr-12 py-3.5 text-aya-text placeholder:text-aya-text-muted/50 focus:border-brand-purple/50 focus:ring-1 focus:ring-brand-purple/50 outline-none transition-all font-medium text-[15px]"
                    placeholder="••••••••••••"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 text-aya-text-muted hover:text-aya-text hover:bg-aya-base rounded-md transition-all"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <AnimatePresence>
                {!isLogin && (
                  <motion.div
                    initial={{ opacity: 0, height: 0, overflow: 'hidden' }}
                    animate={{ opacity: 1, height: 'auto', overflow: 'visible' }}
                    exit={{ opacity: 0, height: 0, overflow: 'hidden' }}
                    className="space-y-1.5"
                  >
                    <label className="text-xs font-semibold text-aya-text-muted uppercase tracking-wider px-1">
                      Confirm Password
                    </label>
                    <div className="relative">
                      <input
                        type={showPassword ? "text" : "password"}
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        className="w-full bg-aya-surface border border-aya-border rounded-xl pl-4 pr-12 py-3.5 text-aya-text placeholder:text-aya-text-muted/50 focus:border-brand-purple/50 focus:ring-1 focus:ring-brand-purple/50 outline-none transition-all font-medium text-[15px]"
                        placeholder="••••••••••••"
                        required={!isLogin}
                      />
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full py-3.5 mt-4 rounded-xl font-semibold text-[15px] bg-aya-text text-aya-base hover:opacity-90 active:scale-[0.98] transition-all disabled:opacity-50 disabled:pointer-events-none relative overflow-hidden group"
              >
                <span className="relative z-10">{isLogin ? 'Sign In' : 'Create Account'}</span>
                {/* Shimmer effect */}
                <span className="absolute inset-0 opacity-0 group-hover:opacity-20 transition-opacity duration-500 bg-gradient-to-r from-transparent via-aya-base to-transparent -translate-x-full group-hover:translate-x-full ease-out" />
              </button>
            </form>

            <div className="mt-8 text-center">
              <span className="text-aya-text-muted text-sm">
                {isLogin ? "Don't have an account? " : "Already have an account? "}
              </span>
              <button
                type="button"
                onClick={() => {
                  setIsLogin(!isLogin);
                  setError('');
                }}
                className="text-aya-text font-semibold hover:text-brand-purple transition-colors text-sm underline underline-offset-4 decoration-aya-text-muted/30 hover:decoration-brand-purple/50"
              >
                {isLogin ? 'Sign up' : 'Sign in'}
              </button>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
