const STATUS_LABELS = {
  connecting: "Connecting",
  online: "Online",
  limited: "Limited",
  offline: "Offline",
};

export default function Header({ status, onReset, canReset }) {
  return (
    <header className="header">
      <div className="column header-row">
        <div className="brand">
          <span className="logo" aria-hidden="true">F</span>
          <div>
            <h1>FinBase support</h1>
            <p>
              <span className={`dot dot-${status}`} aria-hidden="true" />
              {STATUS_LABELS[status]} · AI-powered financial assistance
            </p>
          </div>
        </div>
        <button type="button" className="button-quiet" onClick={onReset} disabled={!canReset}>
          New conversation
        </button>
      </div>
    </header>
  );
}
