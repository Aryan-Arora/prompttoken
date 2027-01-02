import { createInternalNeonAuth } from "@neondatabase/auth";
import { BetterAuthReactAdapter } from "@neondatabase/auth/react/adapters";

export const connect = (url) => createInternalNeonAuth(url, { adapter: BetterAuthReactAdapter() });
