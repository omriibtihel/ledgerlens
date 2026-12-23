import { useCallback, useEffect, useReducer, useRef } from "react";

import { ApiError } from "../../lib/api/client";
import { askStream } from "../../lib/ask/askStream";
import { conversationReducer, historyFor, isStreaming } from "./conversation";
import { loadConversation, saveConversation } from "./persistence";

let counter = 0;
const nextId = (prefix: string) => `${prefix}-${Date.now().toString(36)}-${(counter++).toString(36)}`;

function messageOf(error: unknown): string {
  if (error instanceof ApiError) return error.detail;
  if (error instanceof Error) return error.message;
  return "Erreur inattendue.";
}

/** Relie l'état de la conversation au flux POST /ask/stream. */
export function useConversation() {
  // La conversation est relue au démarrage et sauvegardée à chaque changement.
  const [state, dispatch] = useReducer(conversationReducer, undefined, () => loadConversation());
  const controller = useRef<AbortController | null>(null);
  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
    saveConversation(state);
  }, [state]);

  useEffect(() => () => controller.current?.abort(), []);

  const ask = useCallback(async (question: string) => {
    const text = question.trim();
    if (text.length < 2 || isStreaming(stateRef.current)) return;
    const history = historyFor(stateRef.current);
    const assistantId = nextId("a");
    dispatch({ type: "ask", userId: nextId("u"), assistantId, question: text });

    const abort = new AbortController();
    controller.current = abort;
    try {
      for await (const event of askStream({ question: text, history }, { signal: abort.signal })) {
        if (event.type === "tool") dispatch({ type: "tool", id: assistantId, call: event.call });
        else if (event.type === "answer") dispatch({ type: "answer", id: assistantId, answer: event.answer });
        else dispatch({ type: "error", id: assistantId, message: event.detail });
      }
    } catch (error) {
      if (abort.signal.aborted) dispatch({ type: "cancel", id: assistantId });
      else dispatch({ type: "error", id: assistantId, message: messageOf(error) });
    } finally {
      if (controller.current === abort) controller.current = null;
    }
  }, []);

  const stop = useCallback(() => controller.current?.abort(), []);

  const reset = useCallback(() => {
    controller.current?.abort();
    dispatch({ type: "reset" });
  }, []);

  return { turns: state.turns, streaming: isStreaming(state), ask, stop, reset };
}
