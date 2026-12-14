// Therapist alerts: polls the open-case queue every 30 s while a therapist page is open.
// Shows the count in the page title and, if the therapist allowed it, a browser notification
// for each new case. This needs no push server, so it only works while Uns is open in a tab.
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";

const POLL_MS = 30_000;
const BASE_TITLE = document.title;

export function useFlagQueue(enabled) {
  const { t } = useTranslation();
  const [queue, setQueue] = useState(null);
  const lastNewest = useRef(null);

  useEffect(() => {
    if (!enabled) return undefined;
    let stopped = false;
    const load = () =>
      api("/therapist/queue")
        .then((q) => {
          if (stopped) return;
          const seen = lastNewest.current;
          if (seen !== null && q.newest_open_id && q.newest_open_id > seen) notifyNewCase(t);
          lastNewest.current = q.newest_open_id ?? seen ?? 0;
          setQueue(q);
        })
        .catch(() => {});
    load();
    const id = setInterval(load, POLL_MS);
    return () => {
      stopped = true;
      clearInterval(id);
    };
  }, [enabled, t]);

  useEffect(() => {
    if (!enabled) return undefined;
    document.title = queue?.open_count ? `(${queue.open_count}) ${BASE_TITLE}` : BASE_TITLE;
    return () => {
      document.title = BASE_TITLE;
    };
  }, [enabled, queue]);

  return queue;
}

function notifyNewCase(t) {
  if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
  try {
    new Notification(t("therapist.new_case"), { body: t("therapist.new_case_d"), tag: "uns-new-case" });
  } catch {
    /* some mobile browsers only allow notifications from a service worker */
  }
}

export const notificationState = () =>
  typeof Notification === "undefined" ? "unsupported" : Notification.permission;
