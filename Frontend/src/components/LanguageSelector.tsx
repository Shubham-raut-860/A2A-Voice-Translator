import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Search, ChevronDown, Check } from 'lucide-react';
import { Language } from '../lib/api';
import { cn } from '../lib/utils';

interface LanguageSelectorProps {
  value: string;
  onChange: (value: string) => void;
  languages: Language[];
  recentLanguages: string[];
}

export function LanguageSelector({ value, onChange, languages, recentLanguages }: LanguageSelectorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState("");
  const dropdownRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const selectedLanguage = languages.find(l => l.code === value);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const filteredLanguages = languages.filter(l => 
    l.name.toLowerCase().includes(search.toLowerCase()) || 
    l.code.toLowerCase().includes(search.toLowerCase())
  );

  const [highlightedIndex, setHighlightedIndex] = useState(0);

  useEffect(() => {
    setHighlightedIndex(0);
  }, [search, isOpen]);

  useEffect(() => {
    if (isOpen && listRef.current) {
      const activeEl = listRef.current.querySelector('[data-highlighted="true"]');
      if (activeEl) {
        activeEl.scrollIntoView({ block: 'nearest' });
      }
    }
  }, [highlightedIndex, isOpen]);

  const handleSelect = (code: string) => {
    onChange(code);
    setIsOpen(false);
    setSearch("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      setIsOpen(false);
      return;
    }
    
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlightedIndex(prev => Math.min(prev + 1, filteredLanguages.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlightedIndex(prev => Math.max(prev - 1, 0));
    } else if (e.key === "Enter" && filteredLanguages[highlightedIndex]) {
      e.preventDefault();
      handleSelect(filteredLanguages[highlightedIndex].code);
    }
  };

  const onSelectBtnKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      setIsOpen(true);
      setTimeout(() => searchInputRef.current?.focus(), 50);
    }
  };

  return (
    <div className="relative" ref={dropdownRef}>
        <button 
        type="button"
        onClick={() => {
          setIsOpen(!isOpen);
          if (!isOpen) setTimeout(() => searchInputRef.current?.focus(), 50);
        }}
        onKeyDown={onSelectBtnKeyDown}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        className="flex items-center gap-1.5 bg-transparent text-aya-text outline-none cursor-pointer hover:text-brand-purple transition-colors focus-visible:ring-2 focus-visible:ring-brand-purple rounded"
      >
        <span className="font-medium">{selectedLanguage?.name || value}</span>
        <motion.span
          animate={{ rotate: isOpen ? 180 : 0 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
          className="inline-flex opacity-50"
        >
          <ChevronDown className="w-4 h-4" />
        </motion.span>
      </button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: -6, scaleY: 0.9 }}
            animate={{ opacity: 1, y: 0, scaleY: 1 }}
            exit={{ opacity: 0, y: -6, scaleY: 0.9 }}
            transition={{ duration: 0.18, ease: [0.16, 1, 0.3, 1] }}
            style={{ transformOrigin: 'top left' }}
            className="absolute top-full left-0 mt-2 w-64 rounded-xl border border-aya-border bg-aya-surface/90 backdrop-blur-xl shadow-2xl z-50 overflow-hidden flex flex-col max-h-[320px]"
            role="listbox"
          >
            <div className="p-3 border-b border-aya-border/50 sticky top-0 bg-aya-surface/90 backdrop-blur-md z-10">
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-4 h-4 text-aya-text-muted" />
                <input
                  ref={searchInputRef}
                  type="text"
                  placeholder="Search languages..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onKeyDown={handleKeyDown}
                  aria-label="Search languages"
                  className="w-full bg-aya-base/50 border border-aya-border/50 rounded-lg py-1.5 pl-9 pr-3 text-sm text-aya-text placeholder:text-aya-text-muted outline-none focus:border-brand-purple/50 transition-colors"
                />
              </div>
            </div>

            <div ref={listRef} className="overflow-y-auto hide-scrollbar p-2 flex-1">
              {search === "" && recentLanguages.length > 0 && (
                <div className="mb-2">
                  <div className="px-3 py-1.5 text-[10px] font-semibold text-aya-text-muted uppercase tracking-wider">
                    Recent
                  </div>
                  {recentLanguages.slice(0, 3).map(code => {
                    const lang = languages.find(l => l.code === code);
                    if (!lang) return null;
                    return (
                      <button
                        key={`recent-${code}`}
                        type="button"
                        onClick={() => handleSelect(code)}
                        className={cn(
                          "w-full flex items-center justify-between px-3 py-2 text-sm rounded-lg transition-colors text-left",
                          value === code ? "bg-brand-purple/10 text-brand-purple" : "hover:bg-aya-base/50 text-aya-text"
                        )}
                      >
                        {lang.name}
                        {value === code && <Check className="w-4 h-4" />}
                      </button>
                    )
                  })}
                  <div className="h-px bg-aya-border/50 my-2 mx-2" />
                </div>
              )}

              <div className="px-3 py-1.5 text-[10px] font-semibold text-aya-text-muted uppercase tracking-wider">
                All Languages
              </div>
              {filteredLanguages.length === 0 ? (
                <div className="py-4 text-center text-sm text-aya-text-muted">
                  No languages found
                </div>
              ) : (
                filteredLanguages.map((lang, idx) => (
                  <button
                    key={lang.code}
                    type="button"
                    role="option"
                    aria-selected={value === lang.code}
                    data-highlighted={highlightedIndex === idx}
                    onClick={() => handleSelect(lang.code)}
                    onMouseEnter={() => setHighlightedIndex(idx)}
                    className={cn(
                      "w-full flex items-center justify-between px-3 py-2 text-sm rounded-lg transition-colors text-left",
                      value === lang.code || highlightedIndex === idx ? "bg-brand-purple/10 text-brand-purple" : "hover:bg-aya-base/50 text-aya-text"
                    )}
                  >
                    {lang.name}
                    {value === lang.code && <Check className="w-4 h-4" />}
                  </button>
                ))
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
