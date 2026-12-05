// SPDX-License-Identifier: Apache-2.0
// Deliberately tiny, render-to-VNodes rich text: assistant answers are never injected as HTML.

export type RichInline =
  | { kind: "text"; text: string }
  | { kind: "strong"; children: RichInline[] }
  | { kind: "cite"; n: number };

export type RichBlock =
  | { kind: "p"; inlines: RichInline[] }
  | { kind: "ul"; items: RichInline[][] }
  | { kind: "ol"; items: RichInline[][] };

function parseCites(text: string): RichInline[] {
  const out: RichInline[] = [];
  const re = /\[(\d{1,2})\]/g;
  let last = 0;
  for (let m = re.exec(text); m; m = re.exec(text)) {
    if (m.index > last) out.push({ kind: "text", text: text.slice(last, m.index) });
    out.push({ kind: "cite", n: Number(m[1]) });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", text: text.slice(last) });
  return out;
}

export function parseInline(text: string): RichInline[] {
  const out: RichInline[] = [];
  const re = /\*\*(.+?)\*\*/g;
  let last = 0;
  for (let m = re.exec(text); m; m = re.exec(text)) {
    if (m.index > last) out.push(...parseCites(text.slice(last, m.index)));
    out.push({ kind: "strong", children: parseCites(m[1] ?? "") });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(...parseCites(text.slice(last)));
  return out;
}

export function parseRichText(src: string): RichBlock[] {
  const blocks: RichBlock[] = [];
  let para: string[] = [];
  let list: { kind: "ul" | "ol"; items: string[] } | null = null;

  const flushPara = () => {
    if (para.length) blocks.push({ kind: "p", inlines: parseInline(para.join(" ")) });
    para = [];
  };
  const flushList = () => {
    if (list) blocks.push({ kind: list.kind, items: list.items.map(parseInline) });
    list = null;
  };

  for (const raw of src.replace(/\r\n/g, "\n").split("\n")) {
    const line = raw.trim();
    if (!line) {
      flushPara();
      flushList();
      continue;
    }
    const ul = /^[-*•]\s+(.*)$/.exec(line);
    const ol = /^\d+[.)]\s+(.*)$/.exec(line);
    const item = ul?.[1] ?? ol?.[1];
    if (item !== undefined) {
      const kind = ul ? "ul" : "ol";
      flushPara();
      if (!list || list.kind !== kind) {
        flushList();
        list = { kind, items: [] };
      }
      list.items.push(item);
      continue;
    }
    flushList();
    para.push(line);
  }
  flushPara();
  flushList();
  return blocks;
}
