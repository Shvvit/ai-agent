# Static application manifest — schema v1

Product Factory can generate a deterministic, offline static application from a JSON manifest. The renderer creates one HTML document with 1–8 navigable anchor views, responsive local CSS and a SHA-256-linked application manifest.

## CLI

1. Create a product with `/product-new <name> | <description>`.
2. Advance it twice until its status is `building`.
3. Place a UTF-8 JSON manifest inside the Astra workspace.
4. Run `/product-application <product_id> | <relative-manifest-path>`.
5. Run the normal product QA transitions, then `/product-package-v2 <product_id>` and `/product-package-v2-verify <product_id>`.

The CLI reads the manifest through the workspace FileManager with a 64 KiB limit. Absolute paths, traversal, symlink escapes, oversized files and invalid JSON are rejected. The manifest is not uploaded or executed. Duplicate JSON object keys and excessive nesting are rejected.

## Contract

The top-level object must contain exactly:

| Field | Allowed values |
|---|---|
| `schema_version` | integer `1` |
| `language` | `pl` or `en` |
| `title` | non-empty string, max 120 characters |
| `description` | non-empty string, max 500 characters |
| `theme` | `modern`, `elegant`, `bold`, `friendly` |
| `pages` | 1–8 views |
| `cta` | `label` and `href` |

Each page has exactly `id`, `title`, `intro`, and `sections`. IDs match `[a-z][a-z0-9-]{0,39}`, must be unique and cannot collide with reserved/generated anchors. Each page supports at most 12 sections. Each section has exactly `heading`, `body`, and `bullets`; each list has at most 8 items.

Limits: title 120 chars, description 500, page title 100, page intro 1,200, section heading 120, section body 2,000, bullet 180, CTA label 80, CTA URL 2,048, canonical manifest 64 KiB and generated HTML 2 MiB. Text is escaped as text; user-provided HTML, CSS and JavaScript are not accepted.

CTA links may point only to an existing in-app anchor or a public HTTPS destination without embedded credentials. External links must use a syntactically valid DNS name or a globally routable IP literal, and only the default HTTPS port (443) is accepted. Loopback/private/link-local/reserved IP literals and localhost/local/internal/LAN hostnames are rejected. This is a static URL validation check; it does not resolve DNS or guarantee where a public hostname will route later. All styling is local and selected from a fixed theme allowlist. The output contains no JavaScript, forms, remote assets, trackers or payment integration.

## Example

```json
{
  "schema_version": 1,
  "language": "pl",
  "title": "Przykładowa firma",
  "description": "Fikcyjna prezentacja usług.",
  "theme": "modern",
  "pages": [
    {
      "id": "start",
      "title": "Usługi",
      "intro": "Poznaj przykładowy zakres usług.",
      "sections": [
        {
          "heading": "Usługa pierwsza",
          "body": "Opis przykładowej usługi.",
          "bullets": ["Zakres A", "Zakres B"]
        }
      ]
    },
    {
      "id": "about",
      "title": "O firmie",
      "intro": "Informacje demonstracyjne.",
      "sections": []
    }
  ],
  "cta": {
    "label": "Kontakt",
    "href": "#contact"
  }
}
```

## Generated files and QA

- `products/<product_id>/index.html` — deterministic static application.
- `products/<product_id>/assets/application-manifest.json` — schema/generator version, page index, HTML size and SHA-256 hashes for the normalized specification and HTML.
- ZIP v2 includes both files and its own delivery manifest. The existing static HTML QA and ZIP verifier remain mandatory.

This is not a full-stack application or online store: it has no server-side routes, database, accounts, dynamic forms, cart, order processing or payment flow. Public hosting and customer-data collection remain disabled pending the separate launch-readiness gates.
