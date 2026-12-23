import { createContext, useContext, type ReactNode } from "react";

import { useConversation } from "./useConversation";

type ConversationApi = ReturnType<typeof useConversation>;

const ConversationContext = createContext<ConversationApi | null>(null);

/** Garde la conversation au niveau de l'application : elle survit au passage par les autres écrans. */
export function ConversationProvider({ children }: { children: ReactNode }) {
  const conversation = useConversation();
  return <ConversationContext.Provider value={conversation}>{children}</ConversationContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components -- le hook va avec son fournisseur
export function useConversationContext(): ConversationApi {
  const ctx = useContext(ConversationContext);
  if (!ctx) throw new Error("useConversationContext doit être utilisé sous <ConversationProvider>");
  return ctx;
}
