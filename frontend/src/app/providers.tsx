import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import { SourcePanelProvider } from "../components/source/SourcePanel";
import { ConversationProvider } from "../features/assistant/ConversationProvider";
import { createQueryClient } from "./queryClient";

/** Fournisseurs de l'application, dans l'ordre où ils dépendent les uns des autres. */
export function AppProviders({ children, client }: { children: ReactNode; client?: QueryClient }) {
  const [queryClient] = useState(() => client ?? createQueryClient());
  return (
    <QueryClientProvider client={queryClient}>
      <SourcePanelProvider>
        <ConversationProvider>{children}</ConversationProvider>
      </SourcePanelProvider>
    </QueryClientProvider>
  );
}
