/** Découpe un extrait en morceaux surlignés ou non, selon les mots de la requête (sans accents ni casse). */

export interface Piece {
  text: string;
  hit: boolean;
}

const fold = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

export function highlight(snippet: string, query: string): Piece[] {
  const terms = [...new Set(fold(query).split(/[^\p{L}\p{N}]+/u).filter((t) => t.length >= 3))];
  if (terms.length === 0) return [{ text: snippet, hit: false }];
  // fold() garde la longueur pour les lettres latines accentuées : les positions restent alignées.
  const folded = fold(snippet);
  const aligned = folded.length === snippet.length;
  const haystack = aligned ? folded : snippet.toLowerCase();
  const marks = new Array<boolean>(snippet.length).fill(false);
  for (const term of terms) {
    let i = haystack.indexOf(term);
    while (i !== -1) {
      marks.fill(true, i, i + term.length);
      i = haystack.indexOf(term, i + term.length);
    }
  }
  const pieces: Piece[] = [];
  for (let i = 0; i < snippet.length; i++) {
    const hit = marks[i] === true;
    const last = pieces[pieces.length - 1];
    if (last && last.hit === hit) last.text += snippet[i];
    else pieces.push({ text: snippet[i]!, hit });
  }
  return pieces;
}
