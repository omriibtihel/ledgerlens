import type { ConversationState, Turn } from "./conversation";

/**
 * Sauvegarde de la conversation dans le navigateur (localStorage), pour la retrouver
 * après un rechargement. Une réponse en cours au moment de la sauvegarde est
 * enregistrée comme interrompue : son flux ne survivra pas au rechargement.
 */
export const CONVERSATION_STORAGE_KEY = "ledgerlens:conversation:v1";
const MAX_TURNS = 60;

export function serialize(state: ConversationState): string {
  const turns: Turn[] = state.turns
    .slice(-MAX_TURNS)
    .map((t) => (t.role === "assistant" && t.status === "streaming" ? { ...t, status: "cancelled" as const } : t));
  return JSON.stringify({ turns });
}

function isTurn(value: unknown): value is Turn {
  if (!value || typeof value !== "object") return false;
  const t = value as Record<string, unknown>;
  if (typeof t.id !== "string") return false;
  if (t.role === "user") return typeof t.text === "string";
  return (
    t.role === "assistant" &&
    ["done", "error", "cancelled"].includes(String(t.status)) &&
    Array.isArray(t.steps) &&
    (t.answer === undefined || (typeof t.answer === "object" && t.answer !== null))
  );
}

/** Relit une sauvegarde ; toute donnée invalide ou d'une ancienne version donne une conversation vide. */
export function deserialize(raw: string | null): ConversationState {
  if (!raw) return { turns: [] };
  try {
    const parsed: unknown = JSON.parse(raw);
    const turns = (parsed as { turns?: unknown }).turns;
    if (!Array.isArray(turns) || !turns.every(isTurn)) return { turns: [] };
    return { turns };
  } catch {
    return { turns: [] };
  }
}

export function loadConversation(storage: Storage | undefined = globalThis.localStorage): ConversationState {
  try {
    return deserialize(storage?.getItem(CONVERSATION_STORAGE_KEY) ?? null);
  } catch {
    return { turns: [] };
  }
}

export function saveConversation(state: ConversationState, storage: Storage | undefined = globalThis.localStorage): void {
  try {
    if (state.turns.length === 0) storage?.removeItem(CONVERSATION_STORAGE_KEY);
    else storage?.setItem(CONVERSATION_STORAGE_KEY, serialize(state));
  } catch {
    // stockage plein ou interdit : la conversation reste en mémoire
  }
}
