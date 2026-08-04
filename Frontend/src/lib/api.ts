export interface Language {
  code: string;
  name: string;
}

export interface TranslationRecord {
  id: string;
  sourceText: string;
  targetText: string;
  sourceLang: string;
  targetLang: string;
  timestamp: string;
}

export interface TranslateResult {
  translatedText: string;
  detectedLang: string;
  latencyMs: number | null;
  cached: boolean;
  warning: string | null;
}

// Vite loads environment variables starting with VITE_
const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export async function fetchLanguages(): Promise<Language[]> {
  try {
    const res = await fetch(`${API_BASE}/languages`);
    if (!res.ok) throw new Error("Failed to fetch languages");
    const data = await res.json();
    
    const languageNames: Record<string, string> = {
      // Indian
      en: "English", hi: "Hindi", mr: "Marathi", ta: "Tamil", te: "Telugu",
      bn: "Bengali", gu: "Gujarati", kn: "Kannada", ml: "Malayalam",
      pa: "Punjabi", ur: "Urdu",
      // European
      fr: "French", es: "Spanish", de: "German", it: "Italian", pt: "Portuguese",
      ru: "Russian", nl: "Dutch", pl: "Polish", uk: "Ukrainian", sv: "Swedish",
      el: "Greek", ro: "Romanian", cs: "Czech", hu: "Hungarian", he: "Hebrew",
      // Asian
      zh: "Chinese", ja: "Japanese", ko: "Korean", ar: "Arabic", fa: "Persian",
      tr: "Turkish", id: "Indonesian", vi: "Vietnamese", th: "Thai",
      // African
      sw: "Swahili",
    };
    
    // Extract unique languages from pairs
    const codes = new Set<string>();
    data.pairs.forEach((p: any) => {
      codes.add(p.source_lang);
      codes.add(p.target_lang);
    });
    
    return Array.from(codes)
      .sort((a, b) => (languageNames[a] || a).localeCompare(languageNames[b] || b))
      .map(code => ({
        code,
        name: languageNames[code] || code.toUpperCase(),
      }));
  } catch (error) {
    console.error("fetchLanguages error, falling back to defaults:", error);
    // Full fallback list — mirrors all pairs in supported_languages.yaml
    return [
      { code: "ar", name: "Arabic" },     { code: "bn", name: "Bengali" },
      { code: "zh", name: "Chinese" },    { code: "cs", name: "Czech" },
      { code: "nl", name: "Dutch" },      { code: "en", name: "English" },
      { code: "fa", name: "Persian" },    { code: "fr", name: "French" },
      { code: "de", name: "German" },     { code: "el", name: "Greek" },
      { code: "gu", name: "Gujarati" },   { code: "he", name: "Hebrew" },
      { code: "hi", name: "Hindi" },      { code: "hu", name: "Hungarian" },
      { code: "id", name: "Indonesian" }, { code: "it", name: "Italian" },
      { code: "ja", name: "Japanese" },   { code: "kn", name: "Kannada" },
      { code: "ko", name: "Korean" },     { code: "ml", name: "Malayalam" },
      { code: "mr", name: "Marathi" },    { code: "pa", name: "Punjabi" },
      { code: "pl", name: "Polish" },     { code: "pt", name: "Portuguese" },
      { code: "ro", name: "Romanian" },   { code: "ru", name: "Russian" },
      { code: "es", name: "Spanish" },    { code: "sw", name: "Swahili" },
      { code: "sv", name: "Swedish" },    { code: "ta", name: "Tamil" },
      { code: "te", name: "Telugu" },     { code: "th", name: "Thai" },
      { code: "tr", name: "Turkish" },    { code: "uk", name: "Ukrainian" },
      { code: "ur", name: "Urdu" },       { code: "vi", name: "Vietnamese" },
    ];
  }
}

/**
 * Detect the likely source language from the text using Unicode script ranges.
 * Returns the detected language code or null if it cannot be determined (Latin text).
 */
export function detectLanguageFromScript(text: string): string | null {
  if (/[\u0900-\u097F]/.test(text)) return "hi";   // Devanagari
  if (/[\u0980-\u09FF]/.test(text)) return "bn";   // Bengali
  if (/[\u0C00-\u0C7F]/.test(text)) return "te";   // Telugu
  if (/[\u0B80-\u0BFF]/.test(text)) return "ta";   // Tamil
  if (/[\u0C80-\u0CFF]/.test(text)) return "kn";   // Kannada
  if (/[\u0D00-\u0D7F]/.test(text)) return "ml";   // Malayalam
  if (/[\u0A00-\u0A7F]/.test(text)) return "pa";   // Gurmukhi (Punjabi)
  if (/[\u0A80-\u0AFF]/.test(text)) return "gu";   // Gujarati
  if (/[\u0600-\u06FF]/.test(text)) return "ar";   // Arabic/Urdu/Persian
  if (/[\u4E00-\u9FFF]/.test(text)) return "zh";   // Chinese
  if (/[\u3040-\u30FF]/.test(text)) return "ja";   // Japanese (hiragana/katakana)
  if (/[\uAC00-\uD7AF]/.test(text)) return "ko";   // Korean
  if (/[\u0400-\u04FF]/.test(text)) return "ru";   // Cyrillic
  if (/[\u0590-\u05FF]/.test(text)) return "he";   // Hebrew
  if (/[\u0E00-\u0E7F]/.test(text)) return "th";   // Thai
  return null; // Latin — can't determine automatically
}

export async function translateText(
  sourceText: string,
  sourceLang: string,
  targetLang: string,
  ephemeral = false
): Promise<TranslateResult> {
  if (!sourceText.trim()) return { translatedText: "", detectedLang: sourceLang, latencyMs: null, cached: false, warning: null };
  
  // Resolve auto-detect
  let resolvedSourceLang = sourceLang;
  if (sourceLang === "auto") {
    resolvedSourceLang = detectLanguageFromScript(sourceText) ?? "en";
  }

  const body = {
    source_text: sourceText,
    source_lang: resolvedSourceLang,
    target_lang: targetLang,
    ephemeral,
  };

  const res = await fetch(`${API_BASE}/translate`, {
    method: "POST",
    headers: { 
      "Content-Type": "application/json",
      "X-Client-Id": "frontend-client"
    },
    body: JSON.stringify(body),
  });
  
  if (res.ok) {
    const data = await res.json();
    return {
      translatedText: data.translated_text,
      detectedLang: resolvedSourceLang,
      latencyMs: data.latency_ms ?? null,
      cached: data.cached ?? false,
      warning: data.warning ?? null,
    };
  }
  
  let errMsg = "Failed to translate text";
  try {
    const errData = await res.json();
    errMsg = errData.detail || errData.message || errMsg;
  } catch { /* ignore */ }
  throw new Error(errMsg);
}

export async function transcribeAudio(audioBlob: Blob, language: string): Promise<string> {
  const formData = new FormData();
  formData.append('file', audioBlob, 'audio.webm');
  formData.append('language', language);

  const res = await fetch(`${API_BASE}/transcribe`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    let errMsg = "Transcription failed";
    try {
      const errData = await res.json();
      errMsg = errData.detail || errMsg;
    } catch { /* ignore */ }
    throw new Error(errMsg);
  }

  const data = await res.json();
  return data.text;
}

export function getUserEmail(): string | null {
  try {
    const sessionStr = localStorage.getItem('aya_session');
    if (sessionStr) {
      const session = JSON.parse(sessionStr);
      if (session.email) return session.email;
    }
  } catch { /* ignore */ }
  return null;
}

export function getHistoryStorageKey(): string {
  const email = getUserEmail();
  if (email) return `aya_history_${email}`;
  return 'aya_history';
}

export async function fetchHistory(): Promise<TranslationRecord[]> {
  // Since the backend does not support user-specific history (our auth is mocked locally),
  // we must load history exclusively from the namespaced localStorage
  // to prevent the global server history from bleeding in or reverting deletions.
  const key = getHistoryStorageKey();
  const saved = localStorage.getItem(key);
  if (saved) {
    try { return JSON.parse(saved); } catch { /* ignore */ }
  }
  return [];
}

// Simple deterministic hash — not cryptographic, good enough for local-only auth
function simpleHash(str: string): string {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = (Math.imul(31, hash) + str.charCodeAt(i)) | 0;
  }
  return hash.toString(36);
}

interface StoredUser {
  email: string;
  passwordHash: string;
  createdAt: number;
}

function getStoredUsers(): Record<string, StoredUser> {
  try {
    return JSON.parse(localStorage.getItem('aya_users') || '{}');
  } catch {
    return {};
  }
}

/**
 * Register a new account. Throws if email already in use or password too short.
 * Persists to localStorage and sets an active session.
 */
export async function registerUser(email: string, password: string): Promise<void> {
  if (!email.trim() || !password.trim()) throw new Error('Email and password are required.');
  
  // Basic email format validation
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(email)) throw new Error('Please enter a valid email address.');
  
  if (password.length < 6) throw new Error('Password must be at least 6 characters.');

  // Simulate async delay
  await new Promise(r => setTimeout(r, 700));

  const users = getStoredUsers();
  const key = email.toLowerCase().trim();

  if (users[key]) throw new Error('An account with this email already exists. Please sign in.');

  users[key] = { email: key, passwordHash: simpleHash(password), createdAt: Date.now() };
  localStorage.setItem('aya_users', JSON.stringify(users));
  localStorage.setItem('aya_session', JSON.stringify({ email: key, loggedInAt: Date.now() }));
}

/**
 * Login with existing credentials. Throws if account not found or password wrong.
 * Updates the session timestamp on success.
 */
export async function loginUser(email: string, password: string): Promise<void> {
  if (!email.trim() || !password.trim()) throw new Error('Email and password are required.');

  // Simulate async delay
  await new Promise(r => setTimeout(r, 600));

  const users = getStoredUsers();
  const key = email.toLowerCase().trim();
  const user = users[key];

  if (!user) throw new Error('No account found with this email. Please sign up first.');
  if (user.passwordHash !== simpleHash(password)) throw new Error('Incorrect password. Please try again.');

  localStorage.setItem('aya_session', JSON.stringify({ email: key, loggedInAt: Date.now() }));
}
