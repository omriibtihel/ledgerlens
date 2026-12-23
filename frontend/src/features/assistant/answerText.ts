/**
 * Découpage d'une réponse de l'agent en blocs et en éléments de texte, sans HTML :
 * le rendu React n'injecte jamais de balisage venu du modèle.
 *
 * Reconnaît le Markdown léger que produit le modèle (**gras**, *italique*, listes,
 * retours à la ligne) et les renvois aux sources « [1] », « [1, 2] ».
 */

export type Inline =
  | { type: "text"; text: string }
  | { type: "strong"; children: Inline[] }
  | { type: "em"; children: Inline[] }
  | { type: "ref"; ref: number }
  | { type: "break" };

export type Block =
  | { type: "paragraph"; children: Inline[] }
  | { type: "list"; ordered: boolean; items: Inline[][] };

/**
 * Note ajoutée par l'agent quand des nombres n'ont pas de source (agent.py, UNGROUNDED_NOTE).
 * L'interface l'affiche sous forme d'avertissement discret plutôt que dans le texte.
 */
const UNGROUNDED_NOTE =
  /\s*Attention : certains nombres de cette réponse ne figurent pas dans les données consultées \([^)]*\)\. Vérifiez-les dans les documents sources\.\s*$/;

export function stripUngroundedNote(text: string): string {
  return text.replace(UNGROUNDED_NOTE, "");
}

// Renvois « [1] », « [1, 2] », et « 【1】 » (crochets lenticulaires de certains modèles).
const INLINE = /(\*\*(.+?)\*\*|__(.+?)__|[[【]\s*(\d{1,3}(?:\s*[,;]\s*\d{1,3})*)\s*[\]】]|(?<![*\w])\*(?!\s)([^*\n]+?)\*(?![*\w])|(?<!\w)_(?!\s)([^_\n]+?)_(?!\w))/g;

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  const pushText = (t: string) => {
    if (!t) return;
    const last = out[out.length - 1];
    if (last?.type === "text") last.text += t;
    else out.push({ type: "text", text: t });
  };
  let index = 0;
  for (const m of text.matchAll(INLINE)) {
    pushText(text.slice(index, m.index));
    index = m.index + m[0].length;
    const [, , strong, strong2, refs, em, em2] = m;
    if (strong !== undefined || strong2 !== undefined) {
      out.push({ type: "strong", children: parseInline(strong ?? strong2 ?? "") });
    } else if (refs !== undefined) {
      for (const n of refs.split(/\s*[,;]\s*/)) out.push({ type: "ref", ref: Number(n) });
    } else {
      out.push({ type: "em", children: parseInline(em ?? em2 ?? "") });
    }
  }
  pushText(text.slice(index));
  return out;
}

function parseLines(lines: string[]): Inline[] {
  const out: Inline[] = [];
  lines.forEach((line, i) => {
    if (i > 0) out.push({ type: "break" });
    out.push(...parseInline(line.trim()));
  });
  return out;
}

const BULLET = /^\s*[-*•]\s+(.*)$/;
const ORDERED = /^\s*\d{1,2}[.)]\s+(.*)$/;
const HEADING = /^\s*#{1,6}\s+(.*)$/;

export function parseAnswer(text: string): Block[] {
  const blocks: Block[] = [];
  const paragraphs = text.replace(/\r\n?/g, "\n").trim().split(/\n\s*\n/);
  for (const para of paragraphs) {
    let pending: string[] = [];
    let list: { ordered: boolean; items: Inline[][] } | null = null;
    const flushPara = () => {
      if (pending.length) blocks.push({ type: "paragraph", children: parseLines(pending) });
      pending = [];
    };
    const flushList = () => {
      if (list) blocks.push({ type: "list", ...list });
      list = null;
    };
    for (const raw of para.split("\n")) {
      if (!raw.trim()) continue;
      const bullet = BULLET.exec(raw);
      const ordered = bullet ? null : ORDERED.exec(raw);
      const item = bullet ?? ordered;
      if (item) {
        flushPara();
        const isOrdered = ordered !== null;
        if (list && list.ordered !== isOrdered) flushList();
        list ??= { ordered: isOrdered, items: [] };
        list.items.push(parseInline(item[1]!.trim()));
        continue;
      }
      flushList();
      const heading = HEADING.exec(raw);
      if (heading) {
        flushPara();
        blocks.push({ type: "paragraph", children: [{ type: "strong", children: parseInline(heading[1]!) }] });
        continue;
      }
      pending.push(raw.replace(/ {2,}$/, "")); // « deux espaces + retour » = saut de ligne Markdown
    }
    flushPara();
    flushList();
  }
  return blocks;
}

/** Numéros de renvoi présents dans le texte, dans l'ordre, sans doublon. */
export function referencedNumbers(blocks: Block[]): number[] {
  const seen = new Set<number>();
  const walk = (nodes: Inline[]) => {
    for (const n of nodes) {
      if (n.type === "ref") seen.add(n.ref);
      else if (n.type === "strong" || n.type === "em") walk(n.children);
    }
  };
  for (const b of blocks) {
    if (b.type === "paragraph") walk(b.children);
    else b.items.forEach(walk);
  }
  return [...seen];
}

/* ------------------------------------------------------------------ affichage progressif */

function inlineLength(nodes: Inline[]): number {
  return nodes.reduce(
    (n, node) =>
      n + (node.type === "text" ? node.text.length : node.type === "strong" || node.type === "em" ? inlineLength(node.children) : 1),
    0,
  );
}

/** Longueur affichable d'une réponse : caractères, plus 1 par renvoi ou saut de ligne. */
export function answerLength(blocks: Block[]): number {
  return blocks.reduce(
    (n, b) => n + (b.type === "paragraph" ? inlineLength(b.children) : b.items.reduce((m, it) => m + inlineLength(it), 0)),
    0,
  );
}

function truncateInline(nodes: Inline[], budget: { left: number }): Inline[] {
  const out: Inline[] = [];
  for (const node of nodes) {
    if (budget.left <= 0) break;
    if (node.type === "text") {
      out.push({ type: "text", text: node.text.slice(0, budget.left) });
      budget.left -= node.text.length;
    } else if (node.type === "strong" || node.type === "em") {
      out.push({ ...node, children: truncateInline(node.children, budget) });
    } else {
      out.push(node);
      budget.left -= 1;
    }
  }
  return out;
}

/** Les `limit` premiers caractères de la réponse, structure conservée (pour l'affichage progressif). */
export function truncateAnswer(blocks: Block[], limit: number): Block[] {
  const budget = { left: limit };
  const out: Block[] = [];
  for (const b of blocks) {
    if (budget.left <= 0) break;
    if (b.type === "paragraph") out.push({ type: "paragraph", children: truncateInline(b.children, budget) });
    else {
      const items: Inline[][] = [];
      for (const it of b.items) {
        if (budget.left <= 0) break;
        items.push(truncateInline(it, budget));
      }
      out.push({ ...b, items });
    }
  }
  return out;
}
