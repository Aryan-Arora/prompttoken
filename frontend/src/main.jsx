import "./resetLink.js";
import { createRoot, hydrateRoot } from "react-dom/client";
import Root from "./Root.jsx";
import "./App.css";

const root = document.getElementById("root");
if (root.hasChildNodes()) {
  hydrateRoot(root, <Root />);
} else {
  createRoot(root).render(<Root />);
}
