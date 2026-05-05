# Chapter 4 diagrams

## PlantUML (recommended if you prefer PlantUML)

Three standalone files (export PNG/SVG from VS Code PlantUML extension or <https://www.plantuml.com/plantuml/uml/>):

- `docs/plantuml/chapter4-figure1-three-tier.puml` — **Figure 4‑1** three-tier architecture  
- `docs/plantuml/chapter4-figure2-modules.puml` — **Figure 4‑2** module overview  
- `docs/plantuml/chapter4-figure3-er-overview.puml` — **Figure 4‑3** high-level ER  

Paste each file’s contents into the PlantUML server; use **Export** to PNG for Word.

---

## Mermaid (alternative)

**How to export (exemplar-style clean figures)**  
1. Open <https://mermaid.live>  
2. Paste **one** diagram block at a time into the editor.  
3. **Actions → PNG/SVG** (or use browser screenshot).  
4. Insert into Word under **Figure 4‑1 … 4‑3** captions.  
5. Optional: set theme to **neutral** in Mermaid Live (or keep default); use **11–12 pt equivalent** by scaling the exported image width in Word (~14–16 cm).

---

## Figure 4‑1 — Three-tier system architecture

```mermaid
flowchart TB
  subgraph PT["Presentation tier (client)"]
    V["Vue 3 + Element Plus\n(Vite :3000)"]
    R["Vue Router + Pinia\n(route guards, session)"]
    X["Axios → /api (dev proxy)"]
  end

  subgraph AT["Application tier (server)"]
    F["Flask REST API (:5000)"]
    J["Flask-JWT-Extended\n(access / refresh)"]
    B["Blueprints\nauth · user · procurement · inventory\nadmin · reports · purchase · …"]
  end

  subgraph DT["Data / coordination tier"]
    M["MySQL InnoDB\nauthoritative relational state"]
    RD["Redis\nSET NX locks (inventory contention)"]
  end

  V --> X
  R --> V
  X -->|"HTTP/JSON"| F
  F --> J
  F --> B
  B --> M
  B --> RD
```

---

## Figure 4‑2 — Overview of major functional modules

Same grouping as `docs/plantuml/chapter4-figure2-modules.puml`: **only intra-module arrows** (no fan-in to Cross-cutting, so nothing crosses the grey band). Tweak in [Mermaid Live](https://mermaid.live): change `flowchart TB` to `LR`, add `direction TB` inside a `subgraph`, or edit `classDef` colours.

```mermaid
%% Figure 4-2 — tweak: try "flowchart LR" for five columns; add "direction TB" inside a subgraph for vertical stacks.
flowchart TB
  classDef cc fill:#f0f0f0,stroke:#888,color:#111
  classDef pr fill:#e8f4fc,stroke:#6a9fb5,color:#111
  classDef inv fill:#e8fce8,stroke:#6a9f6a,color:#111
  classDef cat fill:#fff5e6,stroke:#c9a227,color:#111
  classDef adm fill:#fce8fc,stroke:#a56a9f,color:#111
  classDef note fill:#fff,stroke:#999,color:#333

  subgraph CC["Cross-cutting"]
    AUTH["Authentication & RBAC<br/>JWT login / refresh, server-side permissions"]
  end

  subgraph P["Procurement"]
    REQ["Procurement requests"] --> APP["Approvals workflow"] --> PO["Plans & purchase orders"] --> TRK["Shipment tracking"]
  end

  subgraph I["Inventory"]
    INV["Stock-in / stock-out (dual-lock)"] --> LED["Ledger & stock views"] --> RPT["Alerts & reports"]
  end

  subgraph S["Catalogue & supplier"]
    CAT["Supplies / categories / suppliers"] --> SUP["Supplier portal"]
  end

  subgraph ADM["Administration"]
    USR["Users & departments"] --> AUD["Audit & configuration"]
  end

  LEG["Cross-cutting security applies to all coloured modules.<br/>REST endpoints use JWT and RBAC.<br/>Arrows into Cross-cutting are omitted for readability."]

  style CC fill:#f0f0f0,stroke:#888
  style P fill:#e8f4fc,stroke:#6a9fb5
  style I fill:#e8fce8,stroke:#6a9f6a
  style S fill:#fff5e6,stroke:#c9a227
  style ADM fill:#fce8fc,stroke:#a56a9f
  class AUTH cc
  class REQ,APP,PO,TRK pr
  class INV,LED,RPT inv
  class CAT,SUP cat
  class USR,AUD adm
  class LEG note
```

If `<br/>` does not render in your toolchain, replace with `\n` inside double-quoted labels (Mermaid Live usually supports `<br/>`).

---

## Figure 4‑3 — High-level database entity–relationship overview

> Note: only **core** tables are shown to match a “high-level ER” figure; extension tables (stocktake, notifications, etc.) can be mentioned in the caption if needed.

```mermaid
erDiagram
  DEPARTMENT ||--o{ USER : "employs"
  USER ||--o{ PROCUREMENT_REQUEST : "submits"
  DEPARTMENT ||--o{ PROCUREMENT_REQUEST : "owns"
  PROCUREMENT_REQUEST ||--o{ PROCUREMENT_ITEM : "contains"
  SUPPLY ||--o{ PROCUREMENT_ITEM : "references"
  PROCUREMENT_REQUEST ||--o{ APPROVAL_HISTORY : "records"
  CATEGORY ||--o{ SUPPLY : "classifies"
  SUPPLIER ||--o{ SUPPLY : "optional_primary"
  SUPPLIER ||--o{ SUPPLY_QUOTE : "submits"
  SUPPLY ||--o{ SUPPLY_QUOTE : "priced_by"
  USER }o--o| SUPPLIER : "supplier_account"
  SUPPLY ||--o{ STOCK_TRANSACTION : "ledger"
  USER ||--o{ STOCK_TRANSACTION : "operator"
  SUPPLY ||--o{ STOCK_ALERT : "watches"
  PROCUREMENT_PLAN ||--o{ PURCHASE_ORDER : "generates"
  SUPPLIER ||--o{ PURCHASE_ORDER : "receives"
  PURCHASE_ORDER ||--o{ PURCHASE_ORDER_ITEM : "lines"
  SUPPLY ||--o{ PURCHASE_ORDER_ITEM : "sku"
```

---

## Caption text (paste under each figure)

- **Figure 4‑1.** Three-tier architecture of the proposed procurement and inventory system.  
- **Figure 4‑2.** Overview of major functional modules grouped by procurement, inventory, administration, and supplier-facing capabilities.  
- **Figure 4‑3.** High-level entity–relationship overview of core procurement and inventory tables (simplified for readability).
