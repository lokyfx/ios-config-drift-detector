import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8000";

export default function InventoryEditor() {
  const [data, setData] = useState(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    fetch(`${API}/api/inventory`)
      .then((r) => r.json())
      .then((d) => setData(d.devices ? d : { devices: d }))
      .catch((e) => setMsg(e.message));
  }, []);

  if (!data) return <p>{msg || "Loading..."}</p>;

  const devices = data.devices || {};

  const setField = (name, key, value) => {
    setData((prev) => ({
      ...prev,
      devices: {
        ...prev.devices,
        [name]: { ...prev.devices[name], [key]: value },
      },
    }));
  };

  const renameDevice = (oldName, newName) => {
    if (!newName || newName === oldName) return;
    setData((prev) => {
      const next = {};
      for (const [k, v] of Object.entries(prev.devices)) {
        next[k === oldName ? newName : k] = v;
      }
      return { ...prev, devices: next };
    });
  };

  const addDevice = () => {
    const name = `R${Object.keys(devices).length + 1}`;
    setData((prev) => ({
      ...prev,
      devices: {
        ...prev.devices,
        [name]: { host: "", transport: "ssh", port: 22, env_prefix: name },
      },
    }));
  };

  const removeDevice = (name) => {
    setData((prev) => {
      const next = { ...prev.devices };
      delete next[name];
      return { ...prev, devices: next };
    });
  };

  const save = async () => {
    setMsg("");
    const res = await fetch(`${API}/api/inventory`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    setMsg(res.ok ? "Saved" : `Error ${res.status}`);
  };

    return (
    <div className="inv-editor">
      {Object.entries(devices).map(([name, dev]) => (
        <div className="inv-row" key={name}>
          <input
            className="inv-input inv-name"
            defaultValue={name}
            onBlur={(e) => renameDevice(name, e.target.value.trim())}
          />
          <select
            className="inv-input inv-select"
            value={dev.transport || "ssh"}
            onChange={(e) => setField(name, "transport", e.target.value)}
          >
            <option value="ssh">ssh</option>
            <option value="docker_vtysh">docker_vtysh</option>
          </select>
          <input
            className="inv-input"
            placeholder="host"
            value={dev.host || ""}
            onChange={(e) => setField(name, "host", e.target.value)}
          />

          {dev.transport === "docker_vtysh" ? (
            <input
              className="inv-input inv-wide"
              placeholder="container"
              value={dev.container || ""}
              onChange={(e) => setField(name, "container", e.target.value)}
            />
          ) : (
            <>
              <input
                className="inv-input inv-port"
                type="number"
                placeholder="port"
                value={dev.port ?? 22}
                onChange={(e) => setField(name, "port", Number(e.target.value))}
              />
              <input
                className="inv-input inv-prefix"
                placeholder="env_prefix"
                value={dev.env_prefix || ""}
                onChange={(e) => setField(name, "env_prefix", e.target.value)}
              />
            </>
          )}

          <button type="button" className="inv-btn inv-del" onClick={() => removeDevice(name)}>
            x
          </button>
        </div>
      ))}

      <div className="inv-actions">
        <button type="button" className="inv-btn" onClick={addDevice}>+ Add</button>
        <button type="button" className="inv-btn inv-save" onClick={save}>Save</button>
        {msg && <span className="inv-msg">{msg}</span>}
      </div>
    </div>
  );
}