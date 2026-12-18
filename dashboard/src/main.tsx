import { Component, StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./index.css";

/** A rendering error shows a message and a reload button instead of a blank control-room screen. */
class Boundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  componentDidCatch(error: Error) {
    console.error("console crashed", error);
  }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="h-full grid place-items-center">
        <div className="panel p-5 max-w-md text-center">
          <div className="font-semibold">The console hit an error</div>
          <div className="text-ink-400 text-[12px] mt-1 mono break-all">{String(this.state.error.message)}</div>
          <div className="text-ink-400 text-[12px] mt-2">Incidents, approvals and flights continue on the server.</div>
          <button className="btn btn-primary mt-3" onClick={() => location.reload()}>
            Reload the console
          </button>
        </div>
      </div>
    );
  }
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Boundary>
      <App />
    </Boundary>
  </StrictMode>,
);
