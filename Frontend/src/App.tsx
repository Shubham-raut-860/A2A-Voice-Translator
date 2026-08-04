import { useState, useEffect } from 'react';
import { LandingView } from './components/LandingView';
import { AuthView } from './components/AuthView';
import { TranslatorWorkspace } from './components/TranslatorWorkspace';
import { AnimatePresence, motion } from 'motion/react';

export default function App() {
  // Restore session on reload — if a valid session exists, go straight to app
  const [view, setView] = useState<'landing' | 'auth' | 'app'>(() => {
    try {
      const session = localStorage.getItem('aya_session');
      if (session) {
        const parsed = JSON.parse(session);
        if (parsed?.email) return 'app';
      }
    } catch { /* ignore */ }
    return 'landing';
  });
  const [isDark, setIsDark] = useState(() => {
    try {
      const saved = localStorage.getItem('aya_theme');
      if (saved !== null) return JSON.parse(saved);
    } catch { /* ignore */ }
    return true;
  });

  // Sync theme with <html> class on every change and persist to localStorage
  useEffect(() => {
    const html = document.documentElement;
    if (isDark) {
      html.classList.add('dark');
    } else {
      html.classList.remove('dark');
    }
    localStorage.setItem('aya_theme', JSON.stringify(isDark));
  }, [isDark]);

  const toggleTheme = () => setIsDark(prev => !prev);

  return (
    <div className="w-full h-screen bg-aya-base text-aya-text overflow-hidden relative transition-colors duration-700 ease-in-out">
      <AnimatePresence mode="wait">
        {view === 'landing' && (
          <motion.div 
            key="landing"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ duration: 0.4 }}
            className="w-full h-full absolute inset-0 overflow-y-auto"
          >
            <LandingView onGetStarted={() => setView('auth')} isDark={isDark} toggleTheme={toggleTheme} />
          </motion.div>
        )}
        
        {view === 'auth' && (
          <motion.div 
            key="auth"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 1.02 }}
            transition={{ duration: 0.4 }}
            className="w-full h-full absolute inset-0 z-50 overflow-hidden"
          >
            <AuthView 
              onBack={() => setView('landing')} 
              onAuthed={() => setView('app')} 
            />
          </motion.div>
        )}

        {view === 'app' && (
          <motion.div 
            key="app"
            initial={{ opacity: 0, filter: "blur(10px)" }}
            animate={{ opacity: 1, filter: "blur(0px)" }}
            exit={{ opacity: 0, filter: "blur(10px)" }}
            transition={{ duration: 0.6 }}
            className="w-full h-full absolute inset-0 overflow-hidden"
          >
            <TranslatorWorkspace
              onLogout={() => {
                localStorage.removeItem('aya_session');
                setView('landing');
              }}
              isDark={isDark}
              toggleTheme={toggleTheme}
            />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
