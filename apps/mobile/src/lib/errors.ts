import { ApiError, unwrap as read } from "@bodyscript/api-client";

import i18n from "./i18n";

/** The client's unwrap, with the problems anyone can run into explained in the user's language. */
export async function unwrap<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  try {
    return await read(call);
  } catch (error) {
    if (error instanceof ApiError) {
      const message = explain(error);
      if (message) error.message = message;
      throw error;
    }
    if (error instanceof Error && /network|fetch|internet|connection|timed? ?out/i.test(error.message)) {
      throw new Error(i18n.t("errors.offline"), { cause: error });
    }
    throw error;
  }
}

function explain({ status, retryAfter = 60 }: ApiError): string | undefined {
  if (status === 429) {
    if (retryAfter > 3600) return i18n.t("errors.tomorrow");
    if (retryAfter > 90) return i18n.t("errors.waitMinutes", { minutes: Math.ceil(retryAfter / 60) });
    return i18n.t("errors.waitMoment");
  }
  if (status >= 502 && status <= 504) return i18n.t("errors.busy");
  if (status === 500) return i18n.t("common.somethingWrong");
  return undefined; // the server's own sentence says what to change
}
