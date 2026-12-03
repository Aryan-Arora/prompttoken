export const DESKTOP_BUILD = import.meta.env.VITE_TOKSNIP_DESKTOP === "1";
export const API_URL = (import.meta.env.VITE_API_URL || (import.meta.env.DEV && !DESKTOP_BUILD ? "http://localhost:8000" : "/api")).replace(/\/$/, "");
export const DEFAULT_TOKENIZERS = ["gpt-4o", DESKTOP_BUILD ? "gpt-3.5-4" : "llama"];
export const MODEL_METHODS_AVAILABLE = import.meta.env.VITE_MODEL_METHODS === "1" || import.meta.env.DEV || DESKTOP_BUILD;
