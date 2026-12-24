## Decisions

1. **Own small vocabulary, not Akoma Ntoso yet.** What is known is layout (page, column, paragraph), not legal structure (article, paragraph, point). Akoma Ntoso would force structural claims the extraction cannot support. The namespace is versioned (`urn:parliamentgit:document:1`) so a later export can map it.
2. **Relax NG** because lxml validates it natively and the schema stays readable; the XML is validated when built and again before every transform.
3. **Transform at import time,** store the fragment, serve it. No XSLT runs on a request, and a stylesheet error stops the import rather than a page.
4. **Hardened processing:** `resolve_entities=False, no_network=True, load_dtd=False`; `XSLTAccessControl.DENY_ALL`. The XML is produced by this application, so this is defence in depth.
5. **References are recognised only in their full printed form within one line** and only resolved inside the same dossier. A reference split over two lines is not recognised (known limit).
6. **The stored fragment is trusted HTML** in the template. That is safe because every text node passes through the XSLT serialiser, which escapes it; a test feeds markup through the whole path.

## Risks / Trade-offs

- Stored HTML must be rebuilt when the stylesheet changes → it is rebuilt on every import of the case.
- A pointer such as "identical to document 001, page 3" is linked but not yet used as the text of the pointing document; choosing text stages is the editor's task in the comparison item.
