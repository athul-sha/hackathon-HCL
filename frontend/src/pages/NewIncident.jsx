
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


// All 23 backend test scenarios
const backendScenarios = Array.from(
  { length: 23 },
  (_, i) => `SG-${String(i + 1).padStart(2, "0")}`
);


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

  const custom = !scenario;


  // Reset request key when input changes
  const change = () => {
    key.current = null;
    setError("");
  };


  // Submit incident to backend
  async function submit(e) {

    e.preventDefault();

    if (inFlight.current) return;

    setError("");

    const form = new FormData();

    if (scenario) {

      form.append("scenario_id", scenario);

    } else {

      // Validate disruption notices
      if (!files.length && !text.trim()) {

        setError(
          "Add a disruption notice or enter email text."
        );

        return;
      }

      // Validate ERP snapshot
      if (!snapshot) {

        setError(
          "Upload an ERP snapshot JSON file."
        );

        return;
      }

      // Validate timestamps
      if (
        meta.some(m => !m.timestamp) ||
        (text.trim() && !textMeta.timestamp)
      ) {

        setError(
          "Enter source timestamps for all notices."
        );

        return;
      }


      // Prepare metadata for uploaded files
      const metadata = files.map((f, i) => ({

        source_id: `source-${i + 1}`,

        authority: meta[i].authority,

        timestamp: new Date(
          meta[i].timestamp
        ).toISOString()

      }));


      // Add uploaded documents
      files.forEach(f => {

        form.append("files", f);

      });


      // Convert pasted email into a text file
      if (text.trim()) {

        form.append(
          "files",
          new File(
            [text],
            "email.txt",
            { type: "text/plain" }
          )
        );

        metadata.push({

          source_id:
            `source-${metadata.length + 1}`,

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


    // Prevent duplicate incident requests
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


  // Source metadata input fields
  const metadataFields = (m, update) => (

    <div className="form-row">

      <label>

        Source authority

        <select

          value={m.authority}

          onChange={e =>
            update({
              ...m,
              authority: e.target.value
            })
          }

        >

          <option value="supplier">
            Supplier
          </option>

          <option value="official">
            Official authority
          </option>

          <option value="warehouse">
            Warehouse
          </option>

        </select>

      </label>


      <label>

        Source timestamp

        <input

          type="datetime-local"

          value={m.timestamp}

          onChange={e =>
            update({
              ...m,
              timestamp: e.target.value
            })
          }

        />

      </label>

    </div>
  );


  return (

    <div className="content-narrow">

      {/* Page heading */}

      <div className="page-intro">

        <span className="eyebrow">
          INCIDENT INTAKE
        </span>

        <h1>Analyze a disruption</h1>

        <p>
          Provide supplier notices and ERP data
          to generate a mitigation report.
        </p>

      </div>


      {/* Incident form */}

      <form
        onSubmit={submit}
        className="card panel form"
      >

        <fieldset disabled={busy}>

          {/* Scenario selection */}

          <label>

            Input source

            <select

              value={scenario}

              onChange={e => {

                setScenario(e.target.value);
                change();

              }}

            >

              {DEMO_MODE ? (

                demoScenarios.map(s => (

                  <option
                    key={s.id}
                    value={s.id}
                  >
                    {s.id} — {s.title}
                  </option>

                ))

              ) : (

                <>

                  <option value="">
                    Upload custom documents
                  </option>

                  {backendScenarios.map(s => (

                    <option
                      key={s}
                      value={s}
                    >

                      {s} — Backend test scenario

                    </option>

                  ))}

                </>

              )}

            </select>

          </label>


          {/* Demo mode message */}

          {DEMO_MODE ? (

            <div className="notice">

              <AlertCircle size={19} />

              Demo scenarios are illustrative UI
              fixtures, not actual AI output.
              Document upload is available
              in live mode.

            </div>

          ) : custom ? (

            <>

              {/* Upload disruption notices */}

              <label className="upload">

                <UploadCloud size={32} />

                <strong>
                  Upload disruption notices
                </strong>

                <span>
                  PDF or TXT · multiple files
                </span>

                <input

                  type="file"

                  multiple

                  accept=".pdf,.txt"

                  onChange={e => {

                    const f = Array.from(
                      e.target.files
                    );

                    setFiles(f);

                    setMeta(

                      f.map(() => ({

                        authority: "supplier",
                        timestamp: ""

                      }))

                    );

                    change();

                  }}

                />

              </label>


              {/* Metadata for each uploaded file */}

              {files.map((f, i) => (

                <div

                  className="file-meta"

                  key={`${f.name}-${i}`}

                >

                  <strong>

                    <FileText size={16} />

                    {f.name}

                  </strong>

                  {metadataFields(

                    meta[i],

                    m => {

                      setMeta(old =>
                        old.map((x, j) =>
                          j === i ? m : x
                        )
                      );

                      change();

                    }

                  )}

                </div>

              ))}


              {/* Manual email input */}

              <label>

                Email / disruption text

                <textarea

                  rows="4"

                  value={text}

                  onChange={e => {

                    setText(e.target.value);
                    change();

                  }}

                  placeholder="Paste the supplier's message..."

                />

              </label>


              {/* Metadata for manual email */}

              {text.trim() &&

                metadataFields(

                  textMeta,

                  m => {

                    setTextMeta(m);
                    change();

                  }

                )

              }


              {/* Upload ERP data */}

              <label>

                ERP snapshot (JSON)

                <input

                  type="file"

                  accept=".json,application/json"

                  onChange={e => {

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

              <AlertCircle size={19} />

              <div>

                <strong>
                  Selected scenario: {scenario}
                </strong>

                <p>
                  The backend must load the selected
                  scenario's raw input files.
                  Ground truth must not be used
                  by the AI.
                </p>

                <p>
                  Available test scenarios: 23
                </p>

              </div>

            </div>

          )}

        </fieldset>


        {/* Error message */}

        {error && (

          <div
            role="alert"
            className="error"
          >

            <AlertCircle size={18} />

            {error}

          </div>

        )}


        {/* Analyze button */}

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

          {busy
            ? "Analyzing..."
            : "Analyze disruption"
          }

        </button>

      </form>

    </div>
  );
}
