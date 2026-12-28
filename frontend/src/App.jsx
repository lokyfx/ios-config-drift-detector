import { useEffect, useState } from "react";
import "./App.css";
import handleDownloadJson from "./Download_Report.jsx";
import InventoryEditor from "./UpdateInventory.jsx";

const API_URL = "http://localhost:8000";

export default function App() {
  const [report, setReport] = useState(null);
  const [output, setOutput] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showInventory, setShowInventory] = useState(false);

  useEffect(() => {
    fetch(`${API_URL}/api/report`)
      .then((res) => res.json())
      .then((data) => {
        if (data?.file) setReport(data);
      })
      .catch(() => {});
  }, []);

  async function handleRun() {
    setLoading(true);
    setError("");
    setOutput("");

    try {
      const res = await fetch(`${API_URL}/api/run`, { method: "POST" });
      const data = await res.json();

      if (!data.ok) {
        setError(data.error || "Error running run.py");
      }

      if (data.output) setOutput(data.output);
      if (data.report?.file) setReport(data.report);
    } catch {
      setError(`Can't reach API: (${API_URL})`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <div className="container">
        <header className="header">
          <div>
            <h1 className="title">NetDrift</h1>
            <p className="subtitle">GNS3 Configuration Drift Checker</p>
          </div>
          <div className="inv-toggle-bar">
        <button
          type="button"
          className="button"
          aria-expanded={showInventory}
          onClick={() => setShowInventory((prev) => !prev)}
        >
          {showInventory ? "Hide Inventory" : "Edit Inventory"}
        </button>
      </div>

      {showInventory && <InventoryEditor />}
          <button
            onClick={handleRun}
            disabled={loading}
            className="button"
            style={{
              opacity: loading ? 0.6 : 1,
              cursor: loading ? "not-allowed" : "pointer",
            }}
          >
            {loading ? "Running..." : "Run Drift Check"}
          </button>
          <button
            onClick={() => handleDownloadJson(report)}
            disabled={!report?.data}
            className="button"
            style={{ backgroundColor: "#27272a" }}>
            Export JSON
          </button>
        </header>

        {error && <div className="error-box">{error}</div>}

        <section className="card">
          <div className="card-header">
            <span className="card-title">Latest report</span>
            <span className="badge">
              {report?.file ? report.file : "No loaded report"}
            </span>
          </div>
          <pre className="pre" style={{ maxHeight: 900, overflow: "auto" }}>
            {report?.data
              ? JSON.stringify(report.data, null, 2)
              : "No report to display"}
          </pre>
        </section>
        
        {output && (
          <section className="card">
            <div className="card-header">
              <span className="card-title">stdout</span>
            </div>
            <pre className="pre">{output}</pre>
          </section>
        )}
      </div>
    </div>
  );
}
