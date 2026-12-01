import { ReactNode } from "react";
import { ErrorBoundary as ReactErrorBoundary, FallbackProps } from "react-error-boundary";

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
}

/**
 * [React Concept — ErrorBoundary (Functional Component)]
 * Why ErrorBoundary? If one lazy-loaded tab throws a runtime render error,
 * an ErrorBoundary catches it so the rest of the app (sidebar, other tabs) keeps working.
 *
 * Why `react-error-boundary`? React's native `getDerivedStateFromError` / `componentDidCatch`
 * only exist on class components; `react-error-boundary` wraps that once so all our app
 * components stay 100% functional.
 */
function ErrorFallback({
  error,
  resetErrorBoundary,
  fallbackTitle,
}: FallbackProps & { fallbackTitle?: string }) {
  const message = error instanceof Error ? error.message : String(error);
  return (
    <div className="panel">
      <h2>{fallbackTitle || "Section failed to load"}</h2>
      <p className="sub" style={{ marginTop: 6 }}>
        {message}
      </p>
      <button className="btn-primary" style={{ marginTop: 10 }} onClick={resetErrorBoundary}>
        Retry Section
      </button>
    </div>
  );
}

export function ErrorBoundary({ children, fallbackTitle }: Props) {
  return (
    <ReactErrorBoundary
      fallbackRender={(props) => <ErrorFallback {...props} fallbackTitle={fallbackTitle} />}
    >
      {children}
    </ReactErrorBoundary>
  );
}
