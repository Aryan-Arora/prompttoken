export const PRODUCT_NAME = "Toksnip";
export const REPOSITORY_URL = "https://github.com/Aryan-Arora/prompttoken";
/** Works only while the newest GitHub release has the Mac disk image attached. */
export const APP_DOWNLOAD_URL = `${REPOSITORY_URL}/releases/latest/download/Toksnip-macos-arm64.dmg`;
export const SETUP_COMMAND = "uvx toksnip@latest setup";
export const CLAUDE_MCP_COMMAND = "claude mcp add toksnip -- uvx --from toksnip toksnip-mcp";
export const OPERATOR_NAME = import.meta.env.VITE_TOKSNIP_OPERATOR_NAME?.trim() || "";
export const PRIVACY_EMAIL = import.meta.env.VITE_TOKSNIP_PRIVACY_EMAIL?.trim() || "";
// Public business contact details for the legal and contact pages. Set them in the
// build environment, never in the repository.
export const SUPPORT_EMAIL = import.meta.env.VITE_TOKSNIP_SUPPORT_EMAIL?.trim() || PRIVACY_EMAIL;
export const OPERATOR_ADDRESS = import.meta.env.VITE_TOKSNIP_OPERATOR_ADDRESS?.trim() || "";
export const CONTACT_PHONE = import.meta.env.VITE_TOKSNIP_CONTACT_PHONE?.trim() || "";
export const LEGAL_JURISDICTION = import.meta.env.VITE_TOKSNIP_JURISDICTION?.trim() || "";
export const LEGAL_UPDATED = "25 December 2026";
// One line to paste into Claude Code, Codex or Cursor. The page it names is public/agent-ready.md.
export const AGENT_PROMPT = "Set me up with Toksnip: https://toksnip.com/agent-ready.md";
