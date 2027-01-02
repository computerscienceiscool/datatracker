# Datatracker TODOs

- [x] 010 - Qualify the bounded one-peer PDF Minutes split in native
  Datatracker and the independent compiled mapper. Final code `d400ab0c1`.
- [x] 009 - Implement and independently qualify shared PDF Minutes revisions
  for the existing links in one meeting and owning group. Native concurrency
  and independent mapper recovery passed on `7ef65eb38`.
- [x] 008 - Independently qualify the native Minutes removal and scheduling
  ordering fix. The native and mapper PostgreSQL regression proofs passed.
- [x] 007 - Qualify the mapper against native guarded standalone TXT-to-PDF v2
  (`2f4d8ad1b`). The compiled mapper independently recovered the committed
  revision by GET and verified the old TXT, new PDF and current PDF routes.
- [x] 006 - Qualify the mapper against native standalone Minutes v1
  (`608c56add`). The independent compiled CLI recovered a committed
  revision by GET after a lost response.
- [x] 002 - Version and qualify the isolated reconstruction recipe, pinned
  inputs, settings, private handoff and developer storage (DT-01–03, 06, 08).
- [ ] 003 - Reconcile seed inventory and prove stable-key seed and explicit
  identity bindings (DT-04, 05, 07).
- [ ] 004 - Qualify restart, browser/editor behavior, fresh guide replay and
  independent handoff (DT-09–12, 19).
- [ ] 005 - Audit remaining site references and track scope decisions and
  dependencies (DT-13–18).
- [x] 001 - Complete the disposable native Django MCP 503 material-route
  checkpoint for central TODO 168. [Scope and proof](../docs/coordination-26-09-status.md).
