import { prerender } from "react-dom/static";
import Root from "../src/Root.jsx";
import { GUIDE_DATES, pages, origin } from "../src/search.js";

export { GUIDE_DATES, pages, origin };

export async function render(path) {
  // A static HTML file must contain the full route in place, even for larger
  // Suspense boundaries. Streaming placeholders would require inline JS.
  const { prelude } = await prerender(<div id="root"><Root initialPath={path} /></div>, {
    progressiveChunkSize: Infinity,
    onError(error) { throw error; },
  });
  const html = await new Response(prelude).text();
  // React hoists metadata and resource hints ahead of the root.
  const start = html.indexOf('<div id="root">');
  if (start < 0) throw new Error("Missing rendered content for " + path);
  return { head: html.slice(0, start), body: html.slice(start) };
}
