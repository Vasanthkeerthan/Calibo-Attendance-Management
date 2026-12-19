import React from "react";
import ReactDOM from "react-dom/client";
import "@tabler/core/dist/css/tabler.min.css";
import "./styles/app.css";
import "./styles/system.css";
import "./styles/branding.css";
import App from "./App";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
