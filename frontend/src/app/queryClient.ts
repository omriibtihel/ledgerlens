import { QueryClient } from "@tanstack/react-query";

import { shouldRetry } from "../lib/api/queries";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: shouldRetry,
        staleTime: 5 * 60_000, // les chiffres publiés changent rarement
        refetchOnWindowFocus: false,
      },
    },
  });
}
