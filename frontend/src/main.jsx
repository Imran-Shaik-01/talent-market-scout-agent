import React from "react";
import { createRoot } from "react-dom/client";
import manropeFont from "@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2?url";
import App from "./App.jsx";
import "./styles/index.css";

const fontPreload = document.createElement("link");
fontPreload.rel = "preload";
fontPreload.href = manropeFont;
fontPreload.as = "font";
fontPreload.type = "font/woff2";
fontPreload.crossOrigin = "anonymous";
document.head.append(fontPreload);

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
