import { useEffect, useState } from "react";
import Dashboard from "./pages/Dashboard";
import Products from "./pages/Products";
import Ideas from "./pages/Ideas";
import Trends from "./pages/Trends";
import Competitors from "./pages/Competitors";
import Campaigns from "./pages/Campaigns";
import Studio from "./pages/Studio";
import Approvals from "./pages/Approvals";
import Library from "./pages/Library";
import Performance from "./pages/Performance";
import Brand from "./pages/Brand";
import Settings from "./pages/Settings";

export type PageId =
  | "dashboard" | "products" | "ideas" | "trends" | "competitors" | "campaigns"
  | "studio" | "approvals" | "library" | "performance" | "brand" | "settings";

const NAV: { id: PageId; label: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "products", label: "Products" },
  { id: "ideas", label: "Ideas" },
  { id: "trends", label: "Trends" },
  { id: "competitors", label: "Competitors" },
  { id: "campaigns", label: "Campaigns" },
  { id: "studio", label: "Production Studio" },
  { id: "approvals", label: "Approval Queue" },
  { id: "library", label: "Content Library" },
  { id: "performance", label: "Performance" },
  { id: "brand", label: "Brand Brain" },
  { id: "settings", label: "Settings" },
];

function fromHash(): PageId {
  const raw = window.location.hash.replace(/^#\/?/, "");
  return NAV.some((n) => n.id === raw) ? (raw as PageId) : "dashboard";
}

export default function App() {
  const [page, setPage] = useState<PageId>(fromHash);

  useEffect(() => {
    const onHash = () => setPage(fromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  function go(next: PageId) {
    setPage(next);
    if (window.location.hash !== `#/${next}`) window.location.hash = `#/${next}`;
    window.scrollTo({ top: 0 });
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand-mark">
          AI Content Dept.
          <small>Artificial jewellery studio</small>
        </div>
        {NAV.map((item) => (
          <a
            key={item.id}
            href={`#/${item.id}`}
            className={`nav-item ${page === item.id ? "active" : ""}`}
            onClick={(e) => { e.preventDefault(); go(item.id); }}
          >
            <span>{item.label}</span>
          </a>
        ))}
        <div className="sidebar-foot">Runs locally on this computer. No paid APIs.</div>
      </aside>
      <main className="main">
        {page === "dashboard" && <Dashboard onNavigate={go} />}
        {page === "products" && <Products />}
        {page === "ideas" && <Ideas />}
        {page === "trends" && <Trends />}
        {page === "competitors" && <Competitors />}
        {page === "campaigns" && <Campaigns />}
        {page === "studio" && <Studio />}
        {page === "approvals" && <Approvals />}
        {page === "library" && <Library />}
        {page === "performance" && <Performance />}
        {page === "brand" && <Brand />}
        {page === "settings" && <Settings />}
      </main>
    </div>
  );
}
