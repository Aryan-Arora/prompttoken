const authUrl = import.meta.env.VITE_NEON_AUTH_URL?.replace(/\/$/, "");

function validAuthUrl(value) {
  try {
    return new URL(value).protocol === "https:";
  } catch {
    return false;
  }
}

export const authConfigured = validAuthUrl(authUrl);

// The sign-in library is a third of the site's script, and no page needs it to appear, so it loads on its own.
let client;
function connected() {
  client ??= import("./authClient.js").then((module) => module.connect(authUrl));
  client.catch(() => { client = undefined; }); // a failed download is tried again by the next call
  return client;
}

// The library's own functions by name, such as auth.adapter.signIn.email(...), each waiting for it to load.
// Every one of them is a call that returns a promise.
function whenLoaded(names = []) {
  return new Proxy(() => {}, {
    get: (_, name) => whenLoaded([...names, name]),
    apply: async (_, __, values) => {
      const owner = names.slice(0, -1).reduce((part, name) => part[name], await connected());
      return owner[names.at(-1)](...values);
    },
  });
}

export const auth = !import.meta.env.SSR && authConfigured ? whenLoaded() : null;
