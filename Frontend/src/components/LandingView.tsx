import React, { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence, useInView } from 'motion/react';
import { Sparkles, ArrowRight, Globe2, Sun, Moon, Zap, History, ShieldCheck, Languages, ChevronRight, Star, Mic } from 'lucide-react';

// Live phrase rotator data
const PHRASES = [
  { lang: 'हिन्दी',  text: 'आज आप यहाँ कैसे आए?' },
  { lang: 'TAMIL',   text: 'இன்று நீங்கள் எதற்காக இங்கு வந்தீர்கள்?' },
  { lang: 'বাংলা',  text: 'আজ আপনি এখানে কেন এসেছেন?' },
  { lang: 'ESPAÑOL', text: '¿Cómo puedo ayudarte hoy?' },
  { lang: '日本語',  text: '今日はどのようにお手伝いできますか？' },
  { lang: '한국어',  text: '오늘 어떻게 도와드릴까요?' },
  { lang: 'عربي',    text: 'كيف يمكنني مساعدتك اليوم؟' },
  { lang: 'FRANÇAIS',text: "Comment puis-je vous aider aujourd'hui?" },
  { lang: '普通话',  text: '今天我能为您做什么？' },
  { lang: 'DEUTSCH', text: 'Wie kann ich Ihnen heute helfen?' },
  { lang: 'РУССКИЙ', text: 'Как я могу помочь вам сегодня?' },
  { lang: 'SWAHILI', text: 'Naweza kukusaidia vipi leo?' },
];

const FEATURES = [
  {
    icon: <Languages className="w-5 h-5" />,
    title: 'Tiny Aya (3.35B)',
    desc: 'Powered by Cohere\'s Tiny Aya: a highly efficient 3.35B parameter multilingual text generation family covering 70+ languages.',
  },
  {
    icon: <Mic className="w-5 h-5" />,
    title: 'Cohere Transcribe',
    desc: 'Seamless voice input powered by Cohere Transcribe: a 2B automatic speech recognition model covering 14 languages.',
  },
  {
    icon: <Zap className="w-5 h-5" />,
    title: 'Real-time Speed',
    desc: 'Translations are streamed back in milliseconds. No waiting, no page reloads — just instant, fluid results.',
  },
  {
    icon: <ShieldCheck className="w-5 h-5" />,
    title: 'Privacy First',
    desc: 'Your text stays yours. Ephemeral mode lets you translate without saving anything — zero data retention.',
  },
];

const STEPS = [
  { num: '01', title: 'Choose your languages', desc: 'Pick a source and target language from 101 options, or let Aya auto-detect your input script.' },
  { num: '02', title: 'Type or paste your text', desc: 'Enter any text — a sentence, paragraph, or document. The editor supports all Unicode scripts natively.' },
  { num: '03', title: 'Get your translation', desc: 'Aya processes your request and streams back a high-quality, context-aware translation in real time.' },
];

const LANGUAGE_GRID = [
  'Hindi', 'Tamil', 'Telugu', 'Bengali', 'Marathi', 'Kannada',
  'Malayalam', 'Punjabi', 'Gujarati', 'Urdu', 'Arabic', 'French',
  'Spanish', 'German', 'Japanese', 'Korean', 'Chinese', 'Russian',
  'Portuguese', 'Italian', 'Dutch', 'Turkish', 'Vietnamese', 'Swahili',
];

// Reusable fade-in-up section wrapper
function FadeSection({ children, delay = 0, className = '' }: { children: React.ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: '-80px' });
  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 40 }}
      animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.7, delay, ease: [0.16, 1, 0.3, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function LandingView({
  onGetStarted,
  isDark,
  toggleTheme,
}: {
  onGetStarted: () => void;
  isDark: boolean;
  toggleTheme: () => void;
}) {
  const [phraseIndex, setPhraseIndex] = useState(0);

  useEffect(() => {
    const id = setInterval(() => setPhraseIndex(i => (i + 1) % PHRASES.length), 2800);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="relative w-full overflow-y-auto overflow-x-hidden bg-aya-base transition-colors duration-500 ease-in-out">

      {/* ── Ambient orbs (fixed so they don't scroll) ── */}
      <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden">
        <div className="orb orb-1" />
        <div className="orb orb-2" />
        <div className="orb orb-3" />
      </div>

      {/* Grain texture */}
      <div
        className="fixed inset-0 opacity-[0.025] pointer-events-none z-0"
        style={{
          backgroundImage:
            'url("data:image/svg+xml,%3Csvg viewBox=\'0 0 200 200\' xmlns=\'http://www.w3.org/2000/svg\'%3E%3Cfilter id=\'n\'%3E%3CfeTurbulence type=\'fractalNoise\' baseFrequency=\'0.65\' numOctaves=\'3\' stitchTiles=\'stitch\'/%3E%3C/filter%3E%3Crect width=\'100%25\' height=\'100%25\' filter=\'url(%23n)\'/%3E%3C/svg%3E")',
        }}
      />

      {/* ════════════════════════════════════════
          NAV
      ════════════════════════════════════════ */}
      <nav className="sticky top-0 w-full px-8 py-5 flex justify-between items-center z-30 bg-aya-base/80 backdrop-blur-xl border-b border-aya-border/40">
        <motion.div
          initial={{ opacity: 0, x: -16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="flex items-center gap-2.5"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-purple to-brand-pink flex items-center justify-center shadow-lg shadow-brand-purple/25">
            <Globe2 className="w-4 h-4 text-white" />
          </div>
          <span className="font-display font-semibold text-lg tracking-tight">Aya Translate</span>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, x: 16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="flex items-center gap-3"
        >
          <button
            onClick={toggleTheme}
            className="p-2 rounded-full hover:bg-aya-surface text-aya-text-muted hover:text-aya-text transition-all duration-200"
            title="Toggle theme"
          >
            {isDark ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
          </button>
          <motion.button
            whileHover={{ scale: 1.04 }}
            whileTap={{ scale: 0.96 }}
            onClick={onGetStarted}
            className="px-5 py-2 text-sm font-semibold rounded-full bg-aya-text text-aya-base hover:opacity-90 transition-opacity shadow-sm"
          >
            Sign In
          </motion.button>
        </motion.div>
      </nav>

      {/* ════════════════════════════════════════
          HERO
      ════════════════════════════════════════ */}
      <section className="relative w-full flex flex-col items-center justify-center px-4 pt-24 pb-32 min-h-[92vh]">

        {/* Video bg */}
        <div className="absolute inset-0 pointer-events-none z-0 overflow-hidden opacity-50 dark:opacity-40">
          <video
            autoPlay loop muted playsInline
            className="w-full h-full object-cover"
            src="https://assets.mixkit.co/videos/preview/mixkit-abstract-technology-network-connections-loop-27361-large.mp4"
            style={{
              WebkitMaskImage: 'linear-gradient(to bottom, transparent 0%, black 15%, black 65%, transparent 100%)',
              maskImage: 'linear-gradient(to bottom, transparent 0%, black 15%, black 65%, transparent 100%)',
            }}
          />
        </div>

        <div className="relative z-10 text-center max-w-5xl mx-auto">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.1 }}
            className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border border-brand-purple/30 bg-brand-purple/10 text-brand-purple mb-8 backdrop-blur-sm"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span className="text-xs font-semibold uppercase tracking-wider">Cohere Aya Powered</span>
          </motion.div>

          {/* Headline */}
          <h1 className="text-6xl md:text-[88px] font-display font-bold leading-[1.05] tracking-[-2px] mb-4">
            {['Translation', 'without', 'borders.'].map((word, i) => (
              <motion.span
                key={word}
                initial={{ opacity: 0, y: 40, filter: 'blur(6px)' }}
                animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
                transition={{ duration: 0.7, delay: 0.2 + i * 0.1, ease: [0.16, 1, 0.3, 1] }}
                className="inline-block mr-4 last:mr-0"
              >
                {word}
              </motion.span>
            ))}
            <motion.span
              initial={{ opacity: 0, y: 40, filter: 'blur(6px)' }}
              animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
              transition={{ duration: 0.7, delay: 0.55, ease: [0.16, 1, 0.3, 1] }}
              className="block text-gradient mt-1"
            >
              Powered by Aya.
            </motion.span>
          </h1>

          {/* Subheadline */}
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.65 }}
            className="text-lg md:text-xl text-aya-text-muted max-w-2xl mx-auto font-normal leading-relaxed mt-6"
          >
            Powered by <strong>Tiny Aya</strong> (3.35B model, 70+ languages) and <strong>Cohere Transcribe</strong> (2B ASR model).{' '}
            <span className="text-aya-text/75 font-medium">The world's most accessible multilingual intelligence.</span>
          </motion.p>

          {/* CTAs */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.8 }}
            className="mt-10 flex items-center justify-center gap-4 flex-wrap"
          >
            <motion.button
              onClick={onGetStarted}
              whileHover={{ scale: 1.03, y: -1 }}
              whileTap={{ scale: 0.97 }}
              className="group relative flex items-center gap-3 px-8 py-4 rounded-full font-semibold text-lg overflow-hidden"
              style={{
                background: isDark ? '#ffffff' : '#0a0a0a',
                color: isDark ? '#0a0a0a' : '#ffffff',
                boxShadow: `0 0 0 1px rgba(99,102,241,0.3), 0 8px 32px rgba(99,102,241,0.25), 0 2px 8px rgba(0,0,0,0.15)`,
              }}
            >
              <span className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500"
                style={{ background: 'linear-gradient(105deg, transparent 35%, rgba(99,102,241,0.15) 50%, transparent 65%)' }}
              />
              <span className="relative">Start Translating</span>
              <ArrowRight className="w-5 h-5 relative group-hover:translate-x-1 transition-transform duration-200" />
            </motion.button>

            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' })}
              className="flex items-center gap-2 px-6 py-4 rounded-full font-medium text-base text-aya-text-muted hover:text-aya-text border border-aya-border hover:border-aya-text/20 transition-all"
            >
              Learn more <ChevronRight className="w-4 h-4" />
            </motion.button>
          </motion.div>

          {/* Stats row */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 1.0 }}
            className="mt-16 flex items-center justify-center gap-12 flex-wrap"
          >
            {[
              { value: '101', label: 'Languages' },
              { value: '<200ms', label: 'Avg latency' },
              { value: '∞', label: 'History saved' },
            ].map(s => (
              <div key={s.label} className="text-center">
                <p className="text-3xl font-display font-bold text-aya-text">{s.value}</p>
                <p className="text-sm text-aya-text-muted mt-1">{s.label}</p>
              </div>
            ))}
          </motion.div>
        </div>

        {/* Live phrase card */}
        <motion.div
          initial={{ opacity: 0, y: 60, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.8, delay: 1.1, ease: [0.16, 1, 0.3, 1] }}
          className="mt-20 w-full max-w-2xl relative z-10"
        >
          <div className="absolute -inset-1 rounded-[26px] opacity-25 blur-xl pointer-events-none"
            style={{ background: 'linear-gradient(135deg, #6366f1, #ec4899)' }} />
          <div className="relative rounded-2xl overflow-hidden border border-aya-border shadow-2xl bg-aya-surface backdrop-blur-2xl">
            <div className="flex items-center gap-2 px-4 py-3 border-b border-aya-border bg-aya-surface/80">
              <div className="w-3 h-3 rounded-full bg-[#FF5F56]" />
              <div className="w-3 h-3 rounded-full bg-[#FFBD2E]" />
              <div className="w-3 h-3 rounded-full bg-[#27C93F]" />
              <span className="mx-auto text-xs text-aya-text-muted font-mono tracking-tight">live-inference-preview</span>
            </div>
            <div className="p-8 min-h-[140px] flex flex-col justify-center">
              <AnimatePresence mode="wait">
                <motion.div
                  key={phraseIndex}
                  initial={{ opacity: 0, y: 14, filter: 'blur(4px)' }}
                  animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
                  exit={{ opacity: 0, y: -10, filter: 'blur(4px)' }}
                  transition={{ duration: 0.38, ease: [0.16, 1, 0.3, 1] }}
                  className="space-y-3"
                >
                  <p className="text-[11px] font-bold tracking-[2px] text-brand-purple uppercase">{PHRASES[phraseIndex].lang}</p>
                  <p className="text-3xl font-display font-semibold leading-snug">{PHRASES[phraseIndex].text}</p>
                </motion.div>
              </AnimatePresence>
            </div>
            <motion.div
              key={phraseIndex + '-bar'}
              className="h-0.5 bg-gradient-to-r from-brand-purple to-brand-pink"
              initial={{ scaleX: 0, transformOrigin: 'left' }}
              animate={{ scaleX: 1 }}
              transition={{ duration: 2.8, ease: 'linear' }}
            />
          </div>
        </motion.div>
      </section>

      {/* ════════════════════════════════════════
          FEATURES
      ════════════════════════════════════════ */}
      <section id="features" className="relative z-10 w-full px-6 md:px-12 py-28">
        <FadeSection className="text-center mb-16">
          <span className="text-xs font-bold uppercase tracking-widest text-brand-purple mb-4 block">Why Aya Translate</span>
          <h2 className="text-4xl md:text-5xl font-display font-bold tracking-tight">Built for serious translation work</h2>
          <p className="mt-4 text-aya-text-muted text-lg max-w-xl mx-auto leading-relaxed">
            Every feature is designed to help you communicate faster, more accurately, and with greater context.
          </p>
        </FadeSection>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 max-w-6xl mx-auto">
          {FEATURES.map((f, i) => (
            <FadeSection key={f.title} delay={i * 0.08}>
              <div className="group h-full p-6 rounded-2xl border border-aya-border bg-aya-surface/60 hover:border-brand-purple/30 hover:bg-aya-surface transition-all duration-300 cursor-default">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-brand-purple/20 to-brand-pink/20 border border-brand-purple/20 flex items-center justify-center text-brand-purple mb-5 group-hover:scale-110 transition-transform duration-300">
                  {f.icon}
                </div>
                <h3 className="font-display font-semibold text-lg mb-2">{f.title}</h3>
                <p className="text-sm text-aya-text-muted leading-relaxed">{f.desc}</p>
              </div>
            </FadeSection>
          ))}
        </div>
      </section>

      {/* ════════════════════════════════════════
          HOW IT WORKS
      ════════════════════════════════════════ */}
      <section className="relative z-10 w-full px-6 md:px-12 py-28 bg-aya-surface/30 border-y border-aya-border/50">
        <div className="max-w-5xl mx-auto">
          <FadeSection className="text-center mb-16">
            <span className="text-xs font-bold uppercase tracking-widest text-brand-purple mb-4 block">How it works</span>
            <h2 className="text-4xl md:text-5xl font-display font-bold tracking-tight">Three steps to any language</h2>
          </FadeSection>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 relative">
            {/* Connector line (desktop) */}
            <div className="hidden md:block absolute top-8 left-[16.67%] right-[16.67%] h-px bg-gradient-to-r from-transparent via-brand-purple/30 to-transparent" />

            {STEPS.map((step, i) => (
              <FadeSection key={step.num} delay={i * 0.12} className="relative text-center md:text-left">
                <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl border border-brand-purple/30 bg-gradient-to-br from-brand-purple/10 to-brand-pink/10 mb-6 mx-auto md:mx-0">
                  <span className="font-display font-bold text-xl text-gradient">{step.num}</span>
                </div>
                <h3 className="font-display font-semibold text-xl mb-3">{step.title}</h3>
                <p className="text-aya-text-muted text-sm leading-relaxed">{step.desc}</p>
              </FadeSection>
            ))}
          </div>
        </div>
      </section>

      {/* ════════════════════════════════════════
          LANGUAGES SHOWCASE
      ════════════════════════════════════════ */}
      <section className="relative z-10 w-full px-6 md:px-12 py-28 overflow-hidden">
        <FadeSection className="text-center mb-14">
          <span className="text-xs font-bold uppercase tracking-widest text-brand-purple mb-4 block">Language coverage</span>
          <h2 className="text-4xl md:text-5xl font-display font-bold tracking-tight">101 languages and counting</h2>
          <p className="mt-4 text-aya-text-muted text-lg max-w-xl mx-auto">
            From Indian regional languages to African dialects — Aya covers the languages the world actually speaks.
          </p>
        </FadeSection>

        <FadeSection delay={0.1}>
          <div className="flex flex-wrap justify-center gap-3 max-w-4xl mx-auto">
            {LANGUAGE_GRID.map((lang, i) => (
              <motion.span
                key={lang}
                initial={{ opacity: 0, scale: 0.85 }}
                whileInView={{ opacity: 1, scale: 1 }}
                viewport={{ once: true }}
                transition={{ duration: 0.4, delay: i * 0.03 }}
                className="px-4 py-2 rounded-full border border-aya-border bg-aya-surface/60 text-sm font-medium text-aya-text-muted hover:border-brand-purple/40 hover:text-aya-text hover:bg-aya-surface transition-all cursor-default"
              >
                {lang}
              </motion.span>
            ))}
            <span className="px-4 py-2 rounded-full border border-brand-purple/30 bg-brand-purple/10 text-sm font-semibold text-brand-purple">
              + 77 more
            </span>
          </div>
        </FadeSection>
      </section>

      {/* ════════════════════════════════════════
          FINAL CTA
      ════════════════════════════════════════ */}
      <section className="relative z-10 w-full px-6 md:px-12 py-28">
        <FadeSection>
          <div className="max-w-3xl mx-auto text-center relative">
            {/* Glow */}
            <div className="absolute inset-0 -z-10 blur-3xl opacity-20 rounded-full"
              style={{ background: 'radial-gradient(circle, #6366f1 0%, #ec4899 60%, transparent 80%)' }} />

            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-brand-purple/20 bg-brand-purple/5 text-brand-purple text-xs font-bold uppercase tracking-widest mb-8">
              <Star className="w-3 h-3" /> Free to use
            </div>

            <h2 className="text-4xl md:text-6xl font-display font-bold tracking-tight leading-[1.05] mb-6">
              Ready to translate<br />
              <span className="text-gradient">without limits?</span>
            </h2>
            <p className="text-aya-text-muted text-lg max-w-lg mx-auto mb-10 leading-relaxed">
              Join thousands of users translating text across 101 languages with industry-leading accuracy.
            </p>

            <motion.button
              onClick={onGetStarted}
              whileHover={{ scale: 1.04, y: -2 }}
              whileTap={{ scale: 0.96 }}
              className="inline-flex items-center gap-3 px-10 py-4 rounded-full font-semibold text-lg"
              style={{
                background: 'linear-gradient(135deg, #6366f1 0%, #ec4899 100%)',
                boxShadow: '0 8px 32px rgba(99,102,241,0.4), 0 2px 8px rgba(236,72,153,0.2)',
                color: '#fff',
              }}
            >
              Get started — it's free
              <ArrowRight className="w-5 h-5" />
            </motion.button>
          </div>
        </FadeSection>
      </section>

      {/* Footer */}
      <footer className="relative z-10 border-t border-aya-border/50 px-8 py-8 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-md bg-gradient-to-br from-brand-purple to-brand-pink flex items-center justify-center">
            <Globe2 className="w-3 h-3 text-white" />
          </div>
          <span className="text-sm font-semibold text-aya-text-muted">Aya Translate</span>
        </div>
        <p className="text-xs text-aya-text-muted/50">© 2025 Aya Translate. Powered by Cohere Aya.</p>
        <div className="flex items-center gap-5">
          {['Privacy', 'Terms', 'API'].map(link => (
            <span key={link} className="text-xs text-aya-text-muted/60 hover:text-aya-text cursor-pointer transition-colors">{link}</span>
          ))}
        </div>
      </footer>

    </div>
  );
}
