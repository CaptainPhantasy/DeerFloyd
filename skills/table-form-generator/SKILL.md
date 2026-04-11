# Table & Form Generator

---
name: table-form-generator
description: Generate stunningly beautiful tables and forms with 200% improvement over ASCII/Markdown. Use for dynamic React tables in Next.js or enhanced Markdown in documentation. Trigger when users request "beautiful tables", "interactive forms", or "improved table formatting".
---

## Purpose
Replace ASCII/Markdown tables with **interactive React tables** (Next.js) or **enhanced Markdown tables** (CSS-styled). Ensures 200% improvement in readability and usability.

## Output Formats
1. **React Tables** (Next.js):
   - Dynamic sorting, filtering, pagination.
   - Dark/light mode support.
   - Example:
     ```jsx
     <DynamicTable data={apiResponse} />
     ```
2. **Enhanced Markdown** (Documentation):
   - CSS-styled tables with borders, hover effects.
   - Example:
     ```markdown
     | Header 1 | Header 2 |
     |----------|----------|
     | Data A   | Data B   |
     ```

## Integration
- **Backend**: FastAPI endpoint `/api/tables` (port 10100).
- **Frontend**: Next.js component library.

## Governance
- **Templates**: `.supercache/templates/` (read-only).
- **Metadata**: `SSOT/skill-metadata/table-form-generator/`.

## Test Cases
1. **React Table**: Generate a sortable table from JSON data.
2. **Markdown Table**: Convert ASCII table to styled Markdown.