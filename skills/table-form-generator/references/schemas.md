# Table Data Contracts

## JSON Schema for React Tables
```json
{
  "type": "object",
  "properties": {
    "data": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "id": {"type": "number"},
          "name": {"type": "string"},
          "value": {"type": "number"}
        },
        "required": ["id", "name", "value"]
      }
    }
  },
  "required": ["data"]
}
```

## Markdown Table Style Guide
- **Borders**: Use `|---|` for headers.
- **Alignment**: Left-aligned by default.
- **CSS**: Optional `assets/styles.css` for hover effects.