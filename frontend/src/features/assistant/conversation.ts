import type { AskAnswer, HistoryTurn, ToolCall } from "../../lib/api/types";

/** État d'une conversation, indépendant de React et du réseau (testé dans conversation.test.ts). */

export interface UserTurn {
  id: string;
  role: "user";
  text: string;
}

export interface AssistantTurn {
  id: string;
  role: "assistant";
  status: "streaming" | "done" | "error" | "cancelled";
  steps: ToolCall[];
  answer?: AskAnswer;
  error?: string;
}

export type Turn = UserTurn | AssistantTurn;

export interface ConversationState {
  turns: Turn[];
}

export type ConversationAction =
  | { type: "ask"; userId: string; assistantId: string; question: string }
  | { type: "tool"; id: string; call: ToolCall }
  | { type: "answer"; id: string; answer: AskAnswer }
  | { type: "error"; id: string; message: string }
  | { type: "cancel"; id: string }
  | { type: "reset" };

export const initialConversation: ConversationState = { turns: [] };

function updateAssistant(
  state: ConversationState,
  id: string,
  update: (turn: AssistantTurn) => AssistantTurn,
): ConversationState {
  return {
    turns: state.turns.map((t) => (t.id === id && t.role === "assistant" && t.status === "streaming" ? update(t) : t)),
  };
}

export function conversationReducer(state: ConversationState, action: ConversationAction): ConversationState {
  switch (action.type) {
    case "ask":
      return {
        turns: [
          ...state.turns,
          { id: action.userId, role: "user", text: action.question },
          { id: action.assistantId, role: "assistant", status: "streaming", steps: [] },
        ],
      };
    case "tool":
      return updateAssistant(state, action.id, (t) => ({ ...t, steps: [...t.steps, action.call] }));
    case "answer":
      return updateAssistant(state, action.id, (t) => ({ ...t, status: "done", answer: action.answer }));
    case "error":
      return updateAssistant(state, action.id, (t) => ({ ...t, status: "error", error: action.message }));
    case "cancel":
      return updateAssistant(state, action.id, (t) => ({ ...t, status: "cancelled" }));
    case "reset":
      return initialConversation;
  }
}

export function isStreaming(state: ConversationState): boolean {
  return state.turns.some((t) => t.role === "assistant" && t.status === "streaming");
}

/** L'API accepte 20 tours au plus (AskIn.history). */
export const MAX_HISTORY = 20;

/**
 * Historique à envoyer avec la question suivante : seuls les échanges complets
 * (question + réponse obtenue) sont repris, les plus récents en dernier.
 */
export function historyFor(state: ConversationState): HistoryTurn[] {
  const history: HistoryTurn[] = [];
  state.turns.forEach((turn, i) => {
    const prev = state.turns[i - 1];
    if (turn.role === "assistant" && turn.status === "done" && turn.answer && prev?.role === "user") {
      history.push({ role: "user", content: prev.text }, { role: "assistant", content: turn.answer.answer });
    }
  });
  return history.slice(-MAX_HISTORY);
}
