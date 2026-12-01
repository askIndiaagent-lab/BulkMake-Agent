import { useState } from "react";
import Dashboard from "./pages/Dashboard";
import Products from "./pages/Products";
import Brand from "./pages/Brand";
import Settings from "./pages/Settings";
import ComingSoon from "./pages/ComingSoon";

export type PageId =
  | "dashboard" | "products" | "ideas" | "trends" | "competitors" | "campaigns"
  | "studio" | "approvals" | "library" | "performance" | "brand" | "settings";

const NAV: { id: PageId; label: string; phase?: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "products", label: "Products" },
  { id: "ideas", label: "Ideas", phase: "Phase 4" },
  { id: "trends", label: "Trends", phase: "Phase 3" },
  { id: "competitors", label: "Competitors", phase: "Phase 3" },
  { id: "campaigns", label: "Campaigns", phase: "Phase 6" },
  { id: "studio", label: "Production Studio", phase: "Phase 5" },
  { id: "approvals", label: "Approval Queue", phase: "Phase 6" },
  { id: "library", label: "Content Library", phase: "Phase 6" },
  { id: "performance", label: "Performance", phase: "Phase 7" },
  { id: "brand", label: "Brand Brain" },
  { id: "settings", label: "Settings" },
];

export default function App() {
  const [page, setPage] = useState<PageId>("dashboard");
  const current = NAV.find((n) => n.id === page)!;

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand-mark">
          AI Content Dept.
          <small>Artificial jewellery studio</small>
        </div>
        {NAV.map((item) => (
          <button
            key={item.id}
            className={`nav-item ${page === item.id ? "active" : ""}`}
            onClick={() => setPage(item.id)}
          >
            <span>{item.label}</span>
            {item.phase && <span className="nav-soon">{item.phase}</span>}
          </button>
        ))}
        <div className="sidebar-foot">Runs locally on this computer.</div>
      </aside>
      <main className="main">
        {page === "dashboard" && <Dashboard onNavigate={setPage} />}
        {page === "products" && <Products />}
        {page === "brand" && <Brand />}
        {page === "settings" && <Settings />}
        {!["dashboard", "products", "brand", "settings"].includes(page) && (
          <ComingSoon title={current.label} phase={current.phase ?? ""} />
        )}
      </main>
    </div>
  );
}
