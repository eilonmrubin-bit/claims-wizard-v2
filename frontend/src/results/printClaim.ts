/** Helpers of the "הדפס כתב תביעה" window (PrintClaimButton). */

export interface Exhibit {
  letter: string;
  title: string;
  /** A sheet of the calculation appendix; otherwise a document attached in the window */
  from_appendix: boolean;
}

/** The exhibits whose mark was left on, in the order of printing. */
export const includedExhibits = (exhibits: Exhibit[], excluded: string[]): Exhibit[] =>
  exhibits.filter((e) => !excluded.includes(e.letter));

/** The exhibits that will not be printed: a document, and no file attached. */
export const missingExhibits = (exhibits: Exhibit[], files: Record<string, File[]>): string[] =>
  exhibits.filter((e) => !e.from_appendix && !files[e.letter]?.length).map((e) => e.letter);

async function base64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let text = '';
  // In parts: one call with a whole scan is more arguments than the browser takes
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

/** The attached files as the server takes them: letter → [{ name, data (base64) }]; only of the exhibits to print. */
export async function readFiles(files: Record<string, File[]>, included: Exhibit[]) {
  const out: Record<string, { name: string; data: string }[]> = {};
  for (const { letter } of included) {
    const list = files[letter] ?? [];
    if (list.length) out[letter] = await Promise.all(list.map(async (f) => ({ name: f.name, data: await base64(f) })));
  }
  return out;
}

let frame: HTMLIFrameElement | null = null;

/** Open the print window of a PDF, over the program (a hidden frame holds it). */
export function printPdf(pdf: Blob): Promise<void> {
  if (frame) {
    URL.revokeObjectURL(frame.src);
    frame.remove();
  }
  const f = document.createElement('iframe');
  frame = f; // stays until the next print: removing it would close the print window
  f.setAttribute('aria-hidden', 'true');
  f.tabIndex = -1;
  f.style.cssText = 'position:fixed;width:0;height:0;border:0;visibility:hidden';
  return new Promise((resolve, reject) => {
    f.onload = () => {
      try {
        f.contentWindow!.focus();
        f.contentWindow!.print();
        resolve();
      } catch (e) {
        reject(e);
      }
    };
    f.src = URL.createObjectURL(pdf);
    document.body.appendChild(f);
  });
}
