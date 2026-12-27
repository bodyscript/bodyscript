import { ApiError, createApi } from "@bodyscript/api-client";
import { QueryClient } from "@tanstack/react-query";

import { getAccessToken, useAuth } from "./auth";
import { config } from "./config";

export const api = createApi({
  baseUrl: config.apiUrl,
  getToken: getAccessToken,
  onUnauthorized: () => void useAuth.getState().signOut(),
});

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // A busy server or a weak connection gets three more tries, 1, 2 and 4 seconds apart. Other refusals are final.
      retry: (failures, error) =>
        failures < 3 && !(error instanceof ApiError && error.status < 500 && error.status !== 429),
    },
  },
});
