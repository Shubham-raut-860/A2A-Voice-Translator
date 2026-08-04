import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Volume2, Copy, Share, ArrowRightLeft, Sparkles, LogOut, Check, Mic, PanelLeftClose, PanelLeft, Trash2, X, Sun, Moon, Plus, CheckCircle2, Languages, Radio } from 'lucide-react';
import { fetchLanguages, translateText, fetchHistory, getHistoryStorageKey, getUserEmail, detectLanguageFromScript, transcribeAudio, Language, TranslationRecord } from '../lib/api';
import { cn } from '../lib/utils';
import { LanguageSelector } from './LanguageSelector';

function getRelativeTime(timestamp: string): string {
  const diff = Date.now() - new Date(timestamp).getTime();
  const mins = Math.floor(diff / 60000);
  const hours = Math.floor(diff / 3600000);
  const days = Math.floor(diff / 86400000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  if (hours < 24) return `${hours}h ago`;
  if (days === 1) return 'yesterday';
  return `${days}d ago`;
}

export function TranslatorWorkspace({ onLogout, isDark, toggleTheme }: { onLogout: () => void; isDark: boolean; toggleTheme: () => void }) {
  const [sourceText, setSourceText] = useState("");
  const [targetText, setTargetText] = useState("");
  const [isTranslating, setIsTranslating] = useState(false);
  
  const [languages, setLanguages] = useState<Language[]>([]);
  const [sourceLang, setSourceLang] = useState("en");
  const [targetLang, setTargetLang] = useState("hi");
  const getRecentLangsKey = () => {
    const email = getUserEmail();
    return email ? `aya_recent_langs_${email}` : 'aya_recent_langs';
  };

  const [recentLanguages, setRecentLanguages] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(getRecentLangsKey()) || '[]'); } catch { return []; }
  });
  const [autoDetected, setAutoDetected] = useState(false);
  const [detectedLang, setDetectedLang] = useState<string | null>(null);
  // confidenceScore: null means no real value available — UI hides the badge
  const [confidenceScore, setConfidenceScore] = useState<number | null>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  
  const [history, setHistory] = useState<TranslationRecord[]>([]);
  const [copied, setCopied] = useState(false);
  const [listeningMode, setListeningMode] = useState<'browser' | 'cohere' | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isShared, setIsShared] = useState(false);
  const [isLoadingLanguages, setIsLoadingLanguages] = useState(true);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 3000);
  };

  useEffect(() => {
    fetchLanguages().then(langs => {
      setLanguages(langs);
      setIsLoadingLanguages(false);
    });
    fetchHistory().then(setHistory);
  }, []);

  useEffect(() => {
    if (history.length > 0) {
      localStorage.setItem(getHistoryStorageKey(), JSON.stringify(history));
    }
  }, [history]);

  // Use refs to avoid recreating the global listener on every keystroke
  const stateRef = useRef({ sourceText, sourceLang, targetLang });
  useEffect(() => {
    stateRef.current = { sourceText, sourceLang, targetLang };
  }, [sourceText, sourceLang, targetLang]);

  // Keyboard Shortcuts (Ctrl+Enter, Ctrl+K, Ctrl+B)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        triggerTranslation(stateRef.current.sourceText);
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setSourceText('');
        setTargetText('');
        setConfidenceScore(null);
        setAutoDetected(false);
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 'b') {
        e.preventDefault();
        setIsSidebarOpen(prev => !prev);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Debounced auto-preview (does NOT save to history)
  useEffect(() => {
    const timer = setTimeout(() => {
      previewTranslation(sourceText);
    }, 1200);
    return () => clearTimeout(timer);
  }, [sourceText, sourceLang, targetLang]);

  // Silent preview — translates but does NOT add to history, uses ephemeral=true
  const previewTranslation = async (text: string) => {
    if (!text.trim()) {
      setTargetText("");
      setConfidenceScore(null);
      setLatencyMs(null);
      setAutoDetected(false);
      setDetectedLang(null);
      return;
    }
    setIsTranslating(true);
    try {
      // ephemeral=true: no DB write, no history
      const res = await translateText(text, sourceLang, targetLang, true);
      setTargetText(res.translatedText);
      setIsTranslating(false);
      if (sourceLang === 'auto') {
        setAutoDetected(true);
        setDetectedLang(res.detectedLang);
      }
      // Only use real confidence from backend — never fake it
      setConfidenceScore(null);
      setLatencyMs(res.latencyMs);
    } catch (e) {
      setIsTranslating(false);
      console.error(e);
    }
  };

  // Explicit translate — called on Enter press. Saves to history.
  const triggerTranslation = async (text: string) => {
    if (!text.trim()) return;
    setIsTranslating(true);
    try {
      // ephemeral=false: saves to DB and history
      const res = await translateText(text, sourceLang, targetLang, false);
      setTargetText(res.translatedText);
      setIsTranslating(false);
      if (sourceLang === 'auto') {
        setAutoDetected(true);
        setDetectedLang(res.detectedLang);
      }
      setConfidenceScore(null); // backend doesn't return confidence; remove fake fallback
      setLatencyMs(res.latencyMs);

      // Only add to history on explicit translate
      const resolvedSrc = sourceLang === 'auto' ? res.detectedLang : sourceLang;
      const newRecord: TranslationRecord = {
        id: Date.now().toString(),
        sourceText: text,
        targetText: res.translatedText,
        sourceLang: resolvedSrc,
        targetLang,
        timestamp: new Date().toISOString()
      };
      setHistory(prev => {
        // Deduplicate: don't add if same text+langs already at top
        if (prev.length > 0 && prev[0].sourceText === text &&
            prev[0].sourceLang === resolvedSrc && prev[0].targetLang === targetLang) {
          return prev;
        }
        const next = [newRecord, ...prev].slice(0, 50);
        localStorage.setItem(getHistoryStorageKey(), JSON.stringify(next));
        return next;
      });

      if (res.warning) showToast(res.warning);
    } catch (e: any) {
      setIsTranslating(false);
      console.error(e);
      showToast(e?.message || "Failed to translate text.");
    }
  };

  const startNewChat = () => {
    setSourceText('');
    setTargetText('');
    setConfidenceScore(null);
    setLatencyMs(null);
    setAutoDetected(false);
    setDetectedLang(null);
  };

  const handleCopy = () => {
    if (!targetText) return;
    navigator.clipboard.writeText(targetText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleShare = async () => {
    if (!targetText) return;
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'Aya Translation',
          text: targetText
        });
        setIsShared(true);
        setTimeout(() => setIsShared(false), 2000);
      } catch (e) {
        // user aborted or failed
      }
    } else {
      handleCopy();
      setIsShared(true);
      setTimeout(() => setIsShared(false), 2000);
    }
  };

  const handleTTS = () => {
    if (!targetText) return;
    const utterance = new SpeechSynthesisUtterance(targetText);
    utterance.lang = targetLang;
    window.speechSynthesis.speak(utterance);
  };

  const swapLanguages = () => {
    if (sourceLang === "auto") {
       setSourceLang(targetLang);
       setTargetLang("en");
    } else {
       setSourceLang(targetLang);
       setTargetLang(sourceLang);
    }
    setSourceText(targetText);
    setTargetText(sourceText);
    setAutoDetected(false);
    setConfidenceScore(null);
  };

  const handleSourceLangChange = (code: string) => {
    setSourceLang(code);
    updateRecentLanguages(code);
  };
  
  const handleTargetLangChange = (code: string) => {
    setTargetLang(code);
    updateRecentLanguages(code);
  };

  const updateRecentLanguages = (code: string) => {
    if (code === 'auto') return; // don't store "auto" in recents
    setRecentLanguages(prev => {
      const filtered = prev.filter(l => l !== code);
      const next = [code, ...filtered].slice(0, 5);
      localStorage.setItem(getRecentLangsKey(), JSON.stringify(next));
      return next;
    });
  };

  const exportHistoryJSON = () => {
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(history, null, 2));
    const downloadAnchorNode = document.createElement('a');
    downloadAnchorNode.setAttribute("href", dataStr);
    downloadAnchorNode.setAttribute("download", "aya_translation_history.json");
    document.body.appendChild(downloadAnchorNode);
    downloadAnchorNode.click();
    downloadAnchorNode.remove();
  };

  const exportHistoryCSV = () => {
    if (history.length === 0) return;
    const header = "Source Lang,Target Lang,Source Text,Target Text\n";
    const rows = history.map(h => `"${h.sourceLang}","${h.targetLang}","${h.sourceText.replace(/"/g, '""')}","${(h.targetText || '').replace(/"/g, '""')}"`).join("\n");
    const dataStr = "data:text/csv;charset=utf-8," + encodeURIComponent(header + rows);
    const downloadAnchorNode = document.createElement('a');
    downloadAnchorNode.setAttribute("href", dataStr);
    downloadAnchorNode.setAttribute("download", "aya_translation_history.csv");
    document.body.appendChild(downloadAnchorNode); 
    downloadAnchorNode.click();
    downloadAnchorNode.remove();
  };

  const deleteHistoryItem = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setHistory(prev => {
      const next = prev.filter(record => record.id !== id);
      // Persist immediately — without this the item reappears on reload
      if (next.length > 0) {
        localStorage.setItem(getHistoryStorageKey(), JSON.stringify(next));
      } else {
        localStorage.removeItem(getHistoryStorageKey());
      }
      return next;
    });
  };

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<BlobPart[]>([]);
  const recognitionRef = useRef<any>(null);

  const toggleContinuousSpeechRecognition = () => {
    if (listeningMode === 'browser') {
      if (recognitionRef.current) {
        try { recognitionRef.current.stop(); } catch(e) {}
      }
      setListeningMode(null);
      return;
    }

    if (listeningMode === 'cohere') return; // Don't interrupt cohere recording

    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
      showToast("Real-time speech recognition is not supported in this browser.");
      return;
    }

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SpeechRecognitionAPI = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const recognition = new SpeechRecognitionAPI();
    recognitionRef.current = recognition;
    
    recognition.lang = sourceLang === 'auto' || sourceLang === 'en' ? 'en-US' : sourceLang;
    recognition.continuous = true;
    recognition.interimResults = true;

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    recognition.onresult = (event: any) => {
      let interimTranscript = '';
      let finalTranscript = '';

      for (let i = event.resultIndex; i < event.results.length; ++i) {
        if (event.results[i].isFinal) {
          finalTranscript += event.results[i][0].transcript;
        } else {
          interimTranscript += event.results[i][0].transcript;
        }
      }
      
      if (finalTranscript) setSourceText(prev => (prev + " " + finalTranscript).trim());
    };

    recognition.onerror = (e: any) => {
      setListeningMode(null);
      if (e.error !== 'no-speech') {
        showToast(`Speech recognition error: ${e.error}`);
      }
    };
    
    recognition.onend = () => {
       if (listeningMode === 'browser') setListeningMode(null);
    };

    recognition.start();
    setListeningMode('browser');
  };

  const toggleBatchSpeechRecognition = async () => {
    if (listeningMode === 'cohere') {
      mediaRecorderRef.current?.stop();
      setListeningMode(null);
      return;
    }

    if (listeningMode === 'browser') return; // Don't interrupt browser recording

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        // Clean up tracks
        stream.getTracks().forEach(track => track.stop());
        
        setIsTranslating(true); // show loading state while Cohere processes the high-quality text
        try {
          const langParam = sourceLang === 'auto' ? 'en' : sourceLang;
          const finalCohereText = await transcribeAudio(audioBlob, langParam);
          if (finalCohereText) {
             setSourceText(prev => (prev + " " + finalCohereText).trim());
          }
        } catch (e: any) {
          showToast(`Cohere Transcription failed: ${e.message}`);
        } finally {
          setIsTranslating(false);
        }
      };

      mediaRecorder.start();
      setListeningMode('cohere');
    } catch (e) {
      showToast("Microphone access denied or not supported.");
    }
  };

  return (
    <div className="flex w-full h-screen bg-aya-base text-aya-text overflow-hidden relative">
      <div className="fluid-gradient"></div>
      
      {/* Overlay for mobile */}
      <AnimatePresence>
        {isSidebarOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setIsSidebarOpen(false)}
            className="md:hidden fixed inset-0 bg-black/50 z-20 backdrop-blur-sm"
          />
        )}
      </AnimatePresence>

      {/* Global Toast */}
      <AnimatePresence>
        {toastMessage && (
          <motion.div
            initial={{ opacity: 0, y: -20, x: "-50%" }}
            animate={{ opacity: 1, y: 0, x: "-50%" }}
            exit={{ opacity: 0, y: -20, x: "-50%" }}
            className="fixed top-6 left-1/2 z-50 bg-aya-surface border border-aya-border text-aya-text px-4 py-2 rounded-xl shadow-lg flex items-center justify-center pointer-events-none"
          >
            {toastMessage}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Sidebar */}
      <motion.aside 
        initial={false}
        animate={{ 
          width: isSidebarOpen ? 260 : 0, 
          x: isSidebarOpen ? 0 : -260 
        }}
        transition={{ duration: 0.3, ease: "easeInOut" }}
        className={cn(
          "flex flex-col border-r border-aya-border bg-aya-base/80 md:bg-aya-base/40 backdrop-blur-xl z-30 overflow-hidden absolute md:relative h-full shrink-0",
          !isSidebarOpen && "pointer-events-none md:pointer-events-auto"
        )}
        style={{ left: 0 }}
      >
        <div className="w-[260px] flex flex-col h-full py-6 px-6 gap-6 min-w-[260px]">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-brand-cyan to-brand-purple flex items-center justify-center shadow-lg shadow-brand-purple/20">
                <Languages className="w-5 h-5 text-white" />
              </div>
              <div className="flex flex-col">
                <span className="font-sans font-bold tracking-tighter text-xl leading-none">Aya</span>
                <span className="text-[10px] text-brand-cyan font-medium uppercase tracking-widest leading-none mt-1">Translate</span>
              </div>
            </div>
          </div>

          {/* New Chat button in sidebar */}
          <button
            onClick={startNewChat}
            className={cn(
              "flex items-center gap-2 w-full px-4 py-2.5 rounded-xl bg-aya-surface hover:bg-aya-surface-hover border border-aya-border hover:border-brand-purple/40 transition-all text-sm font-medium text-aya-text-muted hover:text-brand-purple group",
              !sourceText && !targetText ? "pulse-ring" : ""
            )}
          >
            <Plus className="w-4 h-4 group-hover:text-brand-purple transition-colors" />
            New Chat
          </button>

          <div className="flex-1 overflow-y-auto hide-scrollbar space-y-4 pb-16">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-xs font-semibold text-aya-text-muted uppercase tracking-[1px]">
                History
              </h3>
              <div className="flex items-center gap-1">
                <button 
                  onClick={exportHistoryJSON} 
                  disabled={history.length === 0}
                  className={cn("px-1.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded bg-aya-surface border border-aya-border transition-colors", history.length === 0 ? "opacity-50 pointer-events-none text-aya-text-muted" : "text-aya-text-muted hover:text-brand-cyan hover:border-brand-cyan")} 
                  title="Export as JSON"
                >
                  JSON
                </button>
                <button 
                  onClick={exportHistoryCSV} 
                  disabled={history.length === 0}
                  className={cn("px-1.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded bg-aya-surface border border-aya-border transition-colors", history.length === 0 ? "opacity-50 pointer-events-none text-aya-text-muted" : "text-aya-text-muted hover:text-brand-purple hover:border-brand-purple")}
                  title="Export as CSV"
                >
                  CSV
                </button>
                {history.length > 0 && (
                  <button
                    onClick={() => {
                      setHistory([]);
                      localStorage.removeItem(getHistoryStorageKey());
                    }}
                    className="px-1.5 py-1 text-[10px] font-semibold uppercase tracking-wider rounded bg-aya-surface border border-aya-border text-aya-text-muted hover:text-red-400 hover:border-red-400 transition-colors"
                    title="Clear all history"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>
            <div className="space-y-2">
              {history.length === 0 && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex flex-col items-center text-center text-aya-text-muted py-10 gap-3"
                >
                  <div className="w-12 h-12 rounded-2xl bg-aya-surface border border-aya-border flex items-center justify-center">
                    <Languages className="w-5 h-5 opacity-50" />
                  </div>
                  <div>
                    <p className="text-xs font-medium opacity-70">No history yet</p>
                    <p className="text-[11px] opacity-40 mt-0.5">Press ↵ Enter to translate</p>
                  </div>
                </motion.div>
              )}
              {history.map((record) => (
                <motion.div
                  key={record.id}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.25, ease: 'easeOut' }}
                  className="history-item p-3 pl-4 rounded-[10px] bg-aya-surface border border-transparent hover:bg-aya-surface-hover hover:border-aya-border-hover transition-colors cursor-pointer group relative overflow-hidden"
                  onClick={() => {
                    setSourceLang(record.sourceLang);
                    setTargetLang(record.targetLang);
                    setSourceText(record.sourceText);
                    setTargetText(record.targetText);
                  }}
                >
                  <div className="flex items-center gap-2 mb-1 justify-between text-[10px] text-aya-text-muted uppercase pr-6">
                    <span className="truncate" title={`${record.sourceLang} → ${record.targetLang}`}>{record.sourceLang} → {record.targetLang}</span>
                    <span className="shrink-0">{getRelativeTime(record.timestamp)}</span>
                  </div>
                  <p className="text-[13px] text-aya-text opacity-90 truncate mt-1 pr-6">{record.sourceText}</p>
                  
                  <button 
                    onClick={(e) => deleteHistoryItem(record.id, e)}
                    className="absolute top-1/2 -translate-y-1/2 right-2 p-1.5 opacity-0 group-hover:opacity-100 hover:bg-aya-base rounded-md text-aya-text-muted hover:text-red-400 transition-all focus:opacity-100"
                    title="Delete item"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </motion.div>
              ))}
            </div>
          </div>
          
          <div className="absolute bottom-6 left-6 right-6 pt-4 border-t border-aya-border/50 bg-aya-base/40 backdrop-blur-xl">
            <button onClick={onLogout} className="flex items-center gap-3 text-aya-text-muted hover:text-aya-text transition-colors text-sm font-medium p-2 -ml-2 rounded-lg hover:bg-aya-surface w-full" title="Log out">
               <LogOut className="w-4 h-4" />
               Log out
            </button>
          </div>
        </div>
      </motion.aside>

      {/* Main Translation Canvas */}
      <main className="flex-1 flex flex-col relative z-10 overflow-hidden">
        
        {/* Top App Bar */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-aya-border/30 bg-aya-base/50 backdrop-blur-md z-20">
          <div className="flex items-center gap-4">
            <button 
              onClick={() => setIsSidebarOpen(!isSidebarOpen)}
              className="p-2 rounded-xl text-aya-text-muted hover:text-aya-text hover:bg-aya-surface-hover transition-colors"
              title="Toggle Sidebar (Ctrl/⌘+B)"
            >
              {isSidebarOpen ? <PanelLeftClose className="w-5 h-5" /> : <PanelLeft className="w-5 h-5" />}
            </button>
            <div className="hidden md:block h-6 w-px bg-aya-border/50"></div>
            <div>
              <h2 className="text-xl font-semibold m-0 tracking-tight flex items-center gap-2">
                Aya AI <span className="px-1.5 py-0.5 rounded text-[10px] bg-brand-purple/10 text-brand-purple font-bold tracking-widest uppercase">Translation</span>
              </h2>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {/* New Chat button */}
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.97 }}
              onClick={startNewChat}
              className="flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-medium bg-brand-purple/10 text-brand-purple hover:bg-brand-purple/20 border border-brand-purple/20 transition-colors"
              title="New Chat"
            >
              <Plus className="w-4 h-4" />
              <span className="hidden sm:inline">New Chat</span>
            </motion.button>
            {/* Theme toggle */}
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl text-aya-text-muted hover:text-aya-text hover:bg-aya-surface-hover transition-colors"
              title="Toggle theme"
            >
              {isDark ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
            </button>
            {/* Logout (mobile) */}
            <button onClick={onLogout} className="p-2 rounded-xl text-aya-text-muted hover:text-red-400 hover:bg-red-400/10 transition-colors md:hidden" title="Log out">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 p-6 md:p-8 flex flex-col gap-6 overflow-y-auto relative">
          <div className="absolute top-[100px] left-[48px] opacity-[0.03] dark:opacity-10 z-0 pointer-events-none">
            <h1 className="text-[120px] leading-[0.9] m-0 font-extrabold tracking-[-4px] uppercase text-aya-text">
              TRANSLATION<br/>WITHOUT<br/>BORDERS
            </h1>
          </div>

          {/* Translation Split Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 min-h-[400px] z-10 flex-1">
          
          {/* Source Pane */}
          <div className={cn("translation-pane p-6 md:p-8 flex flex-col relative transition-all duration-300", sourceText ? "pane-active" : "")}>
            <div className="text-xs uppercase tracking-[1px] font-semibold text-aya-text-muted mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                Detect Language
                {isLoadingLanguages ? (
                  <div className="w-24 h-6 bg-aya-border/50 rounded animate-pulse" />
                ) : (
                  <LanguageSelector 
                    value={sourceLang}
                    onChange={handleSourceLangChange}
                    languages={[{ code: "auto", name: "Detect Language" }, ...languages]}
                    recentLanguages={recentLanguages}
                  />
                )}
                {autoDetected && sourceText && (
                  <motion.div initial={{ opacity: 0, scale: 0 }} animate={{ opacity: 1, scale: 1 }} className="flex items-center gap-1 text-[10px] text-brand-cyan bg-brand-cyan/10 px-2 py-0.5 rounded-full ml-2">
                    <CheckCircle2 className="w-3 h-3" /> Auto-detected
                  </motion.div>
                )}
              </div>
            </div>
            
            <div className="relative flex-1 flex flex-col min-h-[200px]">
              <textarea
                value={sourceText}
                onChange={(e) => setSourceText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                     e.preventDefault();
                     triggerTranslation(sourceText);
                  }
                }}
                placeholder="Type or paste to translate..."
                className="w-full text-2xl font-light bg-transparent resize-none outline-none placeholder-aya-text-muted hide-scrollbar leading-relaxed text-aya-text flex-1"
              />
              {sourceText && (
                <button
                  type="button"
                  onClick={() => setSourceText("")}
                  className="absolute top-0 right-0 p-1.5 rounded-lg bg-aya-surface/50 text-aya-text-muted hover:text-aya-text hover:bg-aya-surface transition-colors"
                  title="Clear text"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>
            
            <div className="flex justify-between items-end mt-6 gap-3">
               <div className="flex items-center gap-2">
                 <button 
                   onClick={toggleContinuousSpeechRecognition}
                   disabled={listeningMode === 'cohere'}
                   className={cn("w-10 h-10 flex items-center justify-center rounded-[10px] border transition-colors tooltip group relative", listeningMode === 'browser' ? "bg-brand-cyan/20 border-brand-cyan text-brand-cyan" : "bg-aya-surface border-aya-border hover:bg-aya-surface-hover disabled:opacity-50 disabled:cursor-not-allowed")}
                   title="Real-time Dictation (Browser Engine)"
                 >
                   <Radio className={cn("w-5 h-5", listeningMode === 'browser' ? "text-brand-cyan" : "text-aya-text-muted group-hover:text-aya-text")} />
                   {listeningMode === 'browser' && <span className="absolute -top-1 -right-1 w-3 h-3 bg-brand-cyan rounded-full animate-ping" />}
                 </button>

                 <button 
                   onClick={toggleBatchSpeechRecognition}
                   disabled={listeningMode === 'browser'}
                   className={cn("w-10 h-10 flex items-center justify-center rounded-[10px] border transition-colors tooltip group relative", listeningMode === 'cohere' ? "bg-brand-pink/20 border-brand-pink text-brand-pink" : "bg-aya-surface border-aya-border hover:bg-aya-surface-hover disabled:opacity-50 disabled:cursor-not-allowed")}
                   title="High-Accuracy Transcription (Cohere AI)"
                 >
                   <Mic className={cn("w-5 h-5", listeningMode === 'cohere' ? "text-brand-pink" : "text-aya-text-muted group-hover:text-aya-text")} />
                   {listeningMode === 'cohere' && <span className="absolute -top-1 -right-1 w-3 h-3 bg-brand-pink rounded-full animate-ping" />}
                 </button>
               </div>

               <button onClick={swapLanguages} className="w-10 h-10 flex items-center justify-center rounded-[10px] bg-aya-surface border border-aya-border hover:bg-aya-surface-hover transition-colors tooltip group relative">
                 <ArrowRightLeft className="w-5 h-5 text-aya-text-muted group-hover:text-aya-text" />
               </button>
            </div>
          </div>

          {/* Target Pane */}
          <div className="translation-pane p-6 md:p-8 flex flex-col relative transition-all duration-300 overflow-hidden min-h-[300px]">
            <div className="text-xs uppercase tracking-[1px] font-semibold text-aya-text-muted mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                Target Language
                {isLoadingLanguages ? (
                  <div className="w-24 h-6 bg-aya-border/50 rounded animate-pulse" />
                ) : (
                  <LanguageSelector 
                    value={targetLang}
                    onChange={handleTargetLangChange}
                    languages={languages}
                    recentLanguages={recentLanguages}
                  />
                )}
              </div>
              <AnimatePresence>
                {latencyMs !== null && targetText && !isTranslating && (
                  <motion.div 
                    initial={{ opacity: 0, x: 10 }} 
                    animate={{ opacity: 1, x: 0 }} 
                    exit={{ opacity: 0, x: 10 }}
                    className="flex items-center gap-1.5 px-2 py-1 rounded-full bg-aya-surface border border-aya-border text-[10px] font-mono text-aya-text-muted"
                  >
                    <Sparkles className="w-3 h-3 text-brand-cyan" />
                    <span>{latencyMs}ms</span>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            <div className="relative flex-1 flex flex-col">
              {isTranslating ? (
                <div className="w-full h-full flex flex-col gap-3 py-2 opacity-60">
                  <motion.div 
                    animate={{ opacity: [0.5, 0.9, 0.5] }} 
                    transition={{ repeat: Infinity, duration: 1.5, ease: "easeInOut" }}
                    className="h-8 w-11/12 bg-aya-border/50 rounded-lg"
                  />
                  <motion.div 
                    animate={{ opacity: [0.5, 0.9, 0.5] }} 
                    transition={{ repeat: Infinity, duration: 1.5, delay: 0.2, ease: "easeInOut" }}
                    className="h-8 w-3/4 bg-aya-border/50 rounded-lg"
                  />
                  <motion.div 
                    animate={{ opacity: [0.5, 0.9, 0.5] }} 
                    transition={{ repeat: Infinity, duration: 1.5, delay: 0.4, ease: "easeInOut" }}
                    className="h-8 w-1/2 bg-aya-border/50 rounded-lg"
                  />
                </div>
              ) : (
                <AnimatePresence mode="wait">
                  <motion.div
                    key={targetText.slice(0, 40)}
                    initial={{ opacity: 0, y: 10, filter: 'blur(3px)' }}
                    animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
                    transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
                    className="w-full flex-1 text-2xl font-light leading-relaxed text-aya-text overflow-y-auto hide-scrollbar break-words"
                  >
                    {targetText || (
                      <span className="text-aya-text-muted opacity-40 italic flex items-center gap-3 text-xl">
                        <Languages className="w-5 h-5 opacity-50" /> Translation will appear here
                      </span>
                    )}
                  </motion.div>
                </AnimatePresence>
              )}
            </div>
            
            {/* Target Action Bar */}
            <div className="flex justify-end gap-3 mt-6">
              <button onClick={handleTTS} className="w-10 h-10 flex items-center justify-center rounded-[10px] bg-aya-surface border border-aya-border hover:bg-aya-surface-hover transition-colors tooltip group relative">
                <Volume2 className="w-5 h-5 text-aya-text-muted group-hover:text-aya-text" />
              </button>
              <button 
                onClick={handleCopy}
                className="w-10 h-10 flex items-center justify-center rounded-[10px] bg-aya-surface border border-aya-border hover:bg-aya-surface-hover transition-colors tooltip relative group"
              >
                {copied ? <Check className="w-5 h-5 text-brand-cyan" /> : <Copy className="w-5 h-5 text-aya-text-muted group-hover:text-aya-text" />}
              </button>
              <button onClick={handleShare} className="w-10 h-10 flex items-center justify-center rounded-[10px] bg-aya-surface border border-aya-border hover:bg-aya-surface-hover transition-colors tooltip group relative">
                {isShared ? <Check className="w-5 h-5 text-brand-purple" /> : <Share className="w-5 h-5 text-aya-text-muted group-hover:text-aya-text" />}
              </button>
            </div>
          </div>
          
          </div>{/* end Translation Split Grid */}

          <div className="flex justify-between items-center mt-auto z-10 pt-4 border-t border-aya-border/30">
            <div className="text-[10px] md:text-xs text-aya-text-muted flex items-center gap-4">
              <span className="flex items-center gap-1.5"><span className="px-1.5 py-0.5 rounded border border-aya-border bg-aya-surface font-mono">↵</span> Translate</span>
              <span className="flex items-center gap-1.5"><span className="px-1.5 py-0.5 rounded border border-aya-border bg-aya-surface font-mono ml-2">Ctrl/⌘ K</span> Clear</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-[10px] text-aya-text-muted/60 uppercase tracking-widest font-semibold">Secure & Private</span>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
