import { Component, ErrorInfo, ReactNode } from "react";

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
}

interface State {
  hasError: boolean;
  errorMsg: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, errorMsg: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, errorMsg: error.message };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Component error:", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="panel">
          <h2>{this.props.fallbackTitle || "Section failed to load"}</h2>
          <p className="sub" style={{ marginTop: 6 }}>
            {this.state.errorMsg}
          </p>
          <button
            className="btn-primary"
            style={{ marginTop: 10 }}
            onClick={() => this.setState({ hasError: false, errorMsg: "" })}
          >
            Retry Section
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
