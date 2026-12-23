import type { AskAnswer } from "../../lib/api/types";
import { stripUngroundedNote } from "./answerText";

/**
 * Réponse en texte brut, pour le presse-papiers : sans Markdown, renvois [n] conservés,
 * suivie de la liste des sources pour que le texte reste vérifiable une fois collé.
 */
export function answerToPlainText(answer: AskAnswer): string {
  const body = (answer.ungrounded.length ? stripUngroundedNote(answer.answer) : answer.answer)
    .replace(/\*\*(.+?)\*\*|__(.+?)__/g, "$1$2")
    .replace(/(?<![*\w])\*(?!\s)([^*\n]+?)\*(?![*\w])/g, "$1")
    .replace(/^\s*#{1,6}\s+/gm, "")
    .replace(/ {2,}\n/g, "\n")
    .trim();
  if (answer.citations.length === 0) return body;
  const sources = answer.citations.map(
    (c) => `[${c.ref}] ${c.document}, p. ${c.page}${c.label ? ` (${c.label})` : ""}`,
  );
  return `${body}\n\nSources :\n${sources.join("\n")}`;
}
