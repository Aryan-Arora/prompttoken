export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
export const DESKTOP_BUILD = import.meta.env.VITE_TOKSNIP_DESKTOP === "1";
export const DEFAULT_TOKENIZERS = ["gpt-4o", DESKTOP_BUILD ? "gpt-3.5-4" : "llama"];
