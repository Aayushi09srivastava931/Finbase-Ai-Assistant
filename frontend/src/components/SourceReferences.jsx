import { documentUrl } from "../services/api.js";

export default function SourceReferences({ sources = [] }) {
  if (!sources.length) return null;
  return (
    <section className="sources">
      <h3>Sources</h3>
      <ul>
        {sources.map((source) => (
          <li key={`${source.document}-${source.page}-${source.section}`} className="source-card">
            <div className="source-head">
              <a
                href={documentUrl(source.document, source.page)}
                target="_blank"
                rel="noreferrer"
              >
                {source.document}, page {source.page}
              </a>
              <span className="relevance" title="How closely this passage matches the question">
                Relevance {Math.round(source.relevance * 100)}%
              </span>
            </div>
            <div className="source-section">{source.section}</div>
            {source.clause && <div className="source-clause">Reference {source.clause}</div>}
            <details>
              <summary>Show excerpt</summary>
              <p>{source.snippet}</p>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
