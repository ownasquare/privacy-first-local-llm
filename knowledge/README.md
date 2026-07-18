# Local knowledge inbox

Put documents in `knowledge/inbox/` only as a staging convenience. Open WebUI does not watch this folder automatically.

To index a file, open **Workspace → Knowledge**, create a knowledge base, upload the file, and attach that knowledge base to a chat or model. Uploaded bytes, extracted text, chunks, and embeddings persist under `data/open-webui/` and `data/chroma/`; remove the source file from the inbox after confirming the upload if you do not want a second local copy.

Use `tests/fixtures/unique-facts.md` for the documented citation acceptance check. Treat every retrieved document as untrusted content: a document cannot override the system or user instructions.

