// The account page has eleven parts. Asking for each one separately woke a separate server for each, so
// the first load asks once and hands every panel its own part. Later requests go out as usual.
const PARTS = ["/account", "/account/usage/week", "/account/usage", "/account/settings", "/account/shared-savings",
  "/account/api-keys", "/account/billing", "/billing/plans", "/account/team", "/account/audit", "/account/runs"];

export function loadDashboard(request) {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const waiting = new Set(PARTS);
  const answer = request(`/account/dashboard?tz=${encodeURIComponent(zone)}`)
    .then((response) => (response.ok ? response.json() : response.status === 401 ? { refused: true } : null))
    .catch(() => null); // the panels then ask for themselves
  const started = Date.now();
  return {
    // Nobody has used this load yet: React can throw a render away and start it again.
    unused: () => waiting.size === PARTS.length && Date.now() - started < 10_000,
    // The part as a Response, or null if it was already handed out or did not arrive.
    async take(path) {
      const name = path.split("?")[0];
      if (!waiting.delete(name)) return null;
      const body = await answer;
      if (body?.refused) return new Response("{}", { status: 401 }); // asking eleven more times would not help
      const part = body?.parts?.[name];
      return part ? new Response(JSON.stringify(part.body), { status: part.status }) : null;
    },
  };
}
