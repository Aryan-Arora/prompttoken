// Turns an uploaded file into plain text, entirely in the browser: the file itself is never sent
// anywhere. The PDF and Word readers are loaded only when such a file is picked.

export const ACCEPTED_FILES = ".txt,.log,.md,.csv,.json,.pdf,.docx";
export const MAX_FILE_BYTES = 10 * 1024 * 1024;
export const MAX_TEXT_CHARACTERS = 200_000; // also the most a saved result can hold

const PLAIN = ["txt", "log", "md", "csv", "json"];
const BULLET = /^\s*(?:[-•*▪◦]|\d{1,3}[.)])\s+/;

// PDFs store printed lines, not paragraphs. Join the lines of a paragraph so that sentences are
// whole again; start a new paragraph at a visible vertical gap or when the text jumps back up.
export function reflow(items) {
  const lines = [];
  let text = "";
  let top = null;
  let height = 0;
  for (const item of items) {
    if (item.str) {
      if (top === null) top = item.transform[5];
      height = Math.max(height, item.height || 0);
      text += item.str;
    }
    if (item.hasEOL && text.trim()) {
      lines.push({ text: text.trim(), top, height });
      text = "";
      top = null;
      height = 0;
    }
  }
  if (text.trim()) lines.push({ text: text.trim(), top, height });

  let out = "";
  lines.forEach((line, index) => {
    const previous = lines[index - 1];
    if (!previous) {
      out = line.text;
      return;
    }
    const gap = previous.top - line.top;
    if (gap < 0 || gap > 1.7 * (previous.height || line.height || 10)) out += `\n\n${line.text}`;
    else if (BULLET.test(line.text)) out += `\n${line.text}`;
    else if (/[a-z]-$/.test(out) && /^[a-z]/.test(line.text)) out = out.slice(0, -1) + line.text;
    else out += ` ${line.text}`;
  });
  return out;
}

// Count code points like the editor and API, without allocating a second
// copy of a multi-megabyte file. Stop once the limit has been exceeded.
function textLength(text) {
  let length = 0;
  for (const character of text) {
    if (++length > MAX_TEXT_CHARACTERS) break;
  }
  return length;
}

async function readPdf(file) {
  const [pdfjs, worker] = await Promise.all([
    import("pdfjs-dist/legacy/build/pdf.mjs"),
    import("pdfjs-dist/legacy/build/pdf.worker.min.mjs?url"),
  ]);
  pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
  const task = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) });
  try {
    const document = await task.promise;
    const pages = [];
    let length = 0;
    for (let number = 1; number <= document.numPages && length <= MAX_TEXT_CHARACTERS; number += 1) {
      const page = await document.getPage(number);
      const text = reflow((await page.getTextContent()).items);
      length += textLength(text);
      if (text) pages.push(text);
    }
    return pages.join("\n\n");
  } catch (failure) {
    if (failure?.name === "PasswordException") throw new Error("This PDF is password protected.");
    throw new Error("This PDF could not be read. It may be damaged.");
  } finally {
    await task.destroy();
  }
}

async function readWord(file) {
  const mammoth = await import("mammoth");
  try {
    const extract = mammoth.extractRawText || mammoth.default.extractRawText;
    const { value } = await extract({ arrayBuffer: await file.arrayBuffer() });
    return value.replace(/\n{3,}/g, "\n\n").trim();
  } catch {
    throw new Error("This Word file could not be read. Save it as .docx and try again.");
  }
}

export async function readDocument(file) {
  const extension = file.name.split(".").pop().toLowerCase();
  if (extension === "doc") throw new Error("Old .doc files are not supported. Save it as .docx and try again.");
  if (![...PLAIN, "pdf", "docx"].includes(extension)) {
    throw new Error("Upload a text, log, Markdown, CSV, JSON, PDF, or Word (.docx) file.");
  }
  if (file.size > MAX_FILE_BYTES) throw new Error("This file is over 10 MB. Upload a smaller one.");

  let text;
  if (extension === "pdf") text = await readPdf(file);
  else if (extension === "docx") text = await readWord(file);
  else {
    text = (await file.text()).replace(/\r\n?/g, "\n");
    if (text.includes("\u0000")) throw new Error("This does not look like a text file.");
  }

  if (!text.trim()) {
    throw new Error(extension === "pdf"
      ? "No text found. This PDF is probably a scan or images, which cannot be read."
      : "This file has no text.");
  }
  if (text.length > MAX_TEXT_CHARACTERS && textLength(text) > MAX_TEXT_CHARACTERS) {
    throw new Error(`This file has more than ${MAX_TEXT_CHARACTERS.toLocaleString()} characters of text. Upload a shorter part of it.`);
  }
  return { text, kind: extension };
}
