import { useEffect, useRef, useState } from "react";

export interface LiveMessage {
  kind: string; // event | incident | trace | drone | mission | job | resync | hello | ping
  [k: string]: any;
}

/** One WebSocket for the whole console; reconnects by itself. Messages are hints: the app
 *  refetches what changed, and refetches everything after a reconnect. */
export function useLive(onMessage: (m: LiveMessage) => void) {
  const [connected, setConnected] = useState(false);
  const cb = useRef(onMessage);
  cb.current = onMessage;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let stop = false;
    let retry: number | undefined;
    const open = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws`);
      ws.onopen = () => {
        setConnected(true);
        cb.current({ kind: "resync" });
      };
      ws.onclose = () => {
        setConnected(false);
        if (!stop) retry = window.setTimeout(open, 1500);
      };
      ws.onmessage = (e) => cb.current(JSON.parse(e.data));
    };
    open();
    return () => {
      stop = true;
      window.clearTimeout(retry);
      ws?.close();
    };
  }, []);
  return connected;
}
