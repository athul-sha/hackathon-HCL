
import { useState, useRef } from "react";

import {
  UploadCloud,
  FileText,
  Zap,
  AlertCircle
} from "lucide-react";

import {
  DEMO_MODE,
  analyzeIncident,
  errorMessage
} from "../services/api";

import { demoScenarios } from "../mocks/mockData";

export default function NewIncident({ onResult }) {
  const [scenario, setScenario] = useState(
    DEMO_MODE ? "DEMO-01" : ""
  );

  const [files, setFiles] = useState([]);
  const [meta, setMeta] = useState([]);
  const [snapshot, setSnapshot] = useState(null);
  const [text, setText] = useState("");

  const [textMeta, setTextMeta] = useState({
    authority: "supplier",
    timestamp: ""
  });

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const key = useRef(null);
  const inFlight = useRef(false);

  const change = () => {
    key.current = null;
    setError("");
  };

  async function submit(e) {
    e.preventDefault();

    if (inFlight.current) return;

    setError("");

    const form = new FormData();

    if (scenario) {
      form.append("scenario_id", scenario);
    } else {
      if (!files.length && !text.trim()) {
        setError("Add a disruption notice or enter email text.");
        return;
      }

      if (!snapshot) {
        setError("Upload an ERP snapshot JSON file.");
        return;
      }

      if (
        meta.some((m) => !m.timestamp) ||
        (text.trim() && !textMeta.timestamp)
      ) {
        setError("Enter source timestamps for all notices.");
        return;
      }

      const metadata = files.map((file, i) => ({
        source_id: `source-${i + 1}`,
        authority: meta[i].authority,
        timestamp: new Date(meta[i].timestamp).toISOString()
      }));

      files.forEach((file) => {
        form.append("files", file);
      });

      if (text.trim()) {
        form.append(
          "files",
          new File([text], "email.txt", {
            type: "text/plain"
          })
        );

        metadata.push({
          source_id: `source-${metadata.length + 1}`,
          authority: textMeta.authority,
          timestamp: new Date(
            textMeta.timestamp
          ).toISOString()
        });
      }

      form.append(
        "source_metadata",
        JSON.stringify(metadata)
      );

      form.append("erp_snapshot", snapshot);
    }

    if (!key.current) {
      key.current = crypto.randomUUID();
    }

    inFlight.current = true;
    setBusy(true);

    try {
      const report = await analyzeIncident(
        form,
        key.current
      );

      onResult(report);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
      inFlight.current = false;
    }
  }

  function metadataFields(m, update) {
    return (
      <div className="form-row">
        <label>
          Source authority

          <select
            value={m.authority}
            onChange={(e) =>
              update({
                ...m,
                authority: e.target.value
              })
            }
          >
            <option value="supplier">Supplier</option>

            <option value="official">
              Official authority
            </option>

            <option value="warehouse">Warehouse</option>
          </select>
        </label>

        <label>
          Source timestamp

          <input
            type="datetime-local"
            value={m.timestamp}
            onChange={(e) =>
              update({
                ...m,
                timestamp: e.target.value
              })
            }
          />
        </label>
      </div>
    );
  }

  return (
    <div className="content-narrow">
      <div className="page-intro">
        <span className="eyebrow">INCIDENT INTAKE</span>

        <h1>Analyze a disruption</h1>

        <p>
          Provide supplier notices and ERP data to
          generate a mitigation report.
        </p>
      </div>

      <form className="card panel form" onSubmit={submit}>
        <fieldset disabled={busy}>
          <label>
            Input source

            <select
              value={scenario}
              onChange={(e) => {
                setScenario(e.target.value);
                change();
              }}
            >
              {DEMO_MODE ? (
                demoScenarios.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id} — {s.title}
                  </option>
                ))
              ) : (
                <>
                  <option value="">
                    Upload custom documents
                  </option>

                  {Array.from(
                    { length: 8 },
                    (_, i) => `SG-0${i + 1}`
                  ).map((s) => (
                    <option key={s} value={s}>
                      {s} — Backend sample scenario
                    </option>
                  ))}
                </>
              )}
            </select>
          </label>

          {DEMO_MODE ? (
            <div className="notice">
              <AlertCircle size={19} />

              Demo mode uses sample data. Document
              analysis is available in live mode.
            </div>
          ) : !scenario ? (
            <>
              <label className="upload">
                <UploadCloud size={32} />

                <strong>Upload disruption notices</strong>

                <span>PDF or TXT — multiple files</span>

                <input
                  type="file"
                  multiple
                  accept=".pdf,.txt"
                  onChange={(e) => {
                    const selected = Array.from(
                      e.target.files
                    );

                    setFiles(selected);

                    setMeta(
                      selected.map(() => ({
                        authority: "supplier",
                        timestamp: ""
                      }))
                    );

                    change();
                  }}
                />
              </label>

              {files.map((file, i) => (
                <div
                  className="file-meta"
                  key={`${file.name}-${i}`}
                >
                  <strong>
                    <FileText size={16} />
                    {file.name}
                  </strong>

                  {metadataFields(meta[i], (m) => {
                    setMeta((old) =>
                      old.map((x, j) => j === i ? m : x)
                    );

                    change();
                  })}
                </div>
              ))}

              <label>
                Email / Disruption text

                <textarea
                  rows="4"
                  value={text}
                  placeholder="Paste the supplier's message..."
                  onChange={(e) => {
                    setText(e.target.value);
                    change();
                  }}
                />
              </label>

              {text.trim() &&
                metadataFields(textMeta, (m) => {
                  setTextMeta(m);
                  change();
                })}

              <label>
                ERP snapshot (JSON)

                <input
                  type="file"
                  accept=".json,application/json"
                  onChange={(e) => {
                    setSnapshot(
                      e.target.files[0] || null
                    );

                    change();
                  }}
                />
              </label>
            </>
          ) : (
            <div className="notice">
              The backend will load the raw inputs
              for the selected scenario.
            </div>
          )}
        </fieldset>

        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}

        <button
          className="primary"
          type="submit"
          disabled={busy}
        >
          {busy ? (
            <span className="spinner" />
          ) : (
            <Zap size={19} />
          )}

          {busy ? "Analyzing..." : "Analyze disruption"}
        </button>
      </form>
    </div>
  );
}
