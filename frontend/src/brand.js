export const PRODUCT_NAME = "Toksnip";
export const REPOSITORY_URL = "https://github.com/Aryan-Arora/prompttoken";
export const CLAUDE_MCP_COMMAND = "claude mcp add --scope user toksnip -- uvx --from toksnip toksnip-mcp";
export const APP_DOWNLOAD_URL = "https://github.com/Aryan-Arora/prompttoken/releases/latest/download/Toksnip-macos-arm64.dmg";
export const APP_CHECKSUM_URL = APP_DOWNLOAD_URL + ".sha256";
export const OPERATOR_NAME = import.meta.env.VITE_TOKSNIP_OPERATOR_NAME?.trim() || "";
export const PRIVACY_EMAIL = import.meta.env.VITE_TOKSNIP_PRIVACY_EMAIL?.trim() || "";
// Public business contact details for the legal and contact pages. Set them in the
// build environment, never in the repository.
export const SUPPORT_EMAIL = import.meta.env.VITE_TOKSNIP_SUPPORT_EMAIL?.trim() || PRIVACY_EMAIL;
export const OPERATOR_ADDRESS = import.meta.env.VITE_TOKSNIP_OPERATOR_ADDRESS?.trim() || "";
export const CONTACT_PHONE = import.meta.env.VITE_TOKSNIP_CONTACT_PHONE?.trim() || "";
export const LEGAL_JURISDICTION = import.meta.env.VITE_TOKSNIP_JURISDICTION?.trim() || "";
export const LEGAL_UPDATED = "22 December 2026";
