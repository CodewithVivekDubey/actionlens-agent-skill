# Agensi Runtime Compatibility Audit

**Audit basis:** ActionLens repository snapshot at commit `959b7b5`, the live
Agensi ActionLens listing queried during this audit, and Agensi's published
script execution and packaging documentation.

## Executive conclusion

ActionLens currently has two distinct delivery targets:

1. **Agensi marketplace skill (live v1.4):** instruction-led document analysis,
   native host document reading, and optional use of the standalone extraction
   CLI when the buyer's agent has Python, file access and the declared
   dependencies.
2. **Complete self-hosted Python package:** the multi-module runtime
   orchestrator, Gemini adapter, provider disclosure authorization and SQLite
   nonce store. This requires the complete repository package, configured
   provider credentials/network access, an authenticated host disclosure UI,
   and persistent authorization storage.

The second target must not be represented as operating inside the current
Agensi v1.4 listing. No Agensi listing update was performed in this audit.

## Evidence from Agensi's execution model

Agensi documents that the agent writes each script unchanged to a temporary
file, runs it, then removes it. Each script runs independently and cannot read
other files in the package. The packaging guide recommends keeping script
logic below 20 KB where practical. The platform sends the skill instructions
and eligible text files to the agent, but their presence does not make sibling
Python modules importable at execution time.

Official documentation:

- https://www.agensi.io/docs/how-agents-load-skills
- https://www.agensi.io/docs/packaging

## Repository compatibility findings

| Component | Observed structure | Agensi isolated-script result |
|---|---|---|
| `scripts/extract_document.py` | Standalone CLI; no sibling `scripts.*` imports; about 50 KB | Suitable execution shape, provided Python, file access and dependencies exist; exceeds the under-20-KB guideline. |
| `scripts/validate_document_integrity.py` | Imports `validate_evidence_integrity`, `validate_multi_document_security`, and `recommendation_lifecycle` siblings | Not executable as a lone temporary script without bundling/inlining dependencies. |
| `scripts/runtime_orchestrator.py` | About 112 KB and imports numerous sibling package modules | Not executable as a lone Agensi temporary script as shipped. |
| `scripts/gemini_host_adapter.py` | Imports runtime adapter, workflow, security and provider-store siblings | Not executable as a lone Agensi temporary script as shipped. |
| `scripts/provider_authorization_store.py` | Storage classes with standard-library imports; no independent CLI; consumed by the Gemini adapter | The storage file alone does not provide an end-to-end consent flow; it is not present in live v1.4, and SQLite requires durable writable storage. |

The current published Agensi v1.4 delivered-file index does not contain
`gemini_host_adapter.py` or `provider_authorization_store.py`. Its declared
permissions are terminal/shell and file-read; network, environment-variable,
and file-write permissions are not declared. Consequently the Gemini SDK
adapter cannot be treated as active in that listing: it needs outbound
network access and provider credentials, and the durable SQLite backend needs
a writable persistent database path.

## Important implementation/documentation mismatches

1. `SKILL.md` tells the agent that `scripts/validate_document_integrity.py`
   must be explicitly invoked. That is a package-level helper with sibling
   imports, not a standalone Agensi temporary script. The execution target
   needs to be qualified in the instructions.
2. `README.md` and `references/compatibility-and-testing.md` still recorded the
   earlier 473-test regression. The current full suite reported after Phase F
   is 506/506 (116.188 seconds), with a 72/72 focused provider/runtime run.
3. Architecture/security tables still described the provider lifecycle as
   unconnected to transfer operations. The Gemini-specific runtime now
   connects it to a fail-closed API adapter; this is not generic host/network
   enforcement and has not been live-tested against Gemini.
4. The Gemini adapter imports `google.genai` when it creates its own client.
   The audited root `requirements.txt` lists the extraction libraries and
   `jsonschema` but does not list `google-genai`, while compatibility text
   previously described the SDK as registered there. Provider SDK dependency
   declaration must be reconciled before a clean-install/live-adapter claim.

## Recommended release boundary

### Agensi marketplace package

- Keep the current v1.4 listing unchanged until the consolidated release
  decision.
- Use native document reading as the primary path.
- Use only `scripts/extract_document.py` as a standalone script unless a new
  self-contained Agensi-specific helper is separately built and tested.
- Do not instruct the Agensi agent to execute sibling-importing validators or
  the full runtime orchestrator as isolated scripts.
- Do not advertise the Gemini adapter, SQLite authorization store, or provider
  transfer gate as active in v1.4.
- Before a future update, run a real Agensi smoke test using a harmless TXT
  fixture and record exact agent, Python, command, exit status and extraction
  output. This tests the standalone extractor only, not the multi-module
  runtime.

### Self-hosted Python package

- Keep the repository runtime as a complete package with its module directory
  and import path intact.
- Reconcile the optional `google-genai` SDK dependency and its supported pinned
  version in a provider-specific requirements file or documented extra.
- Require a configured Gemini model, securely supplied credential, outbound
  network access, a host UI that genuinely displays disclosure and captures
  authenticated acceptance, and a persistent authorization backend.
- Use SQLite only for processes sharing one supported persistent database
  file. Use a shared transactional store for multiple isolated hosts.
- Complete a controlled live Gemini API verification only when an approved
  credential/budget is available; fake-client tests are not live verification.

## Release decision

**Agensi v1.4:** remain live and unchanged. It is an instruction-led/native
reading skill with a standalone extraction path, not the complete Phase F
Gemini-enabled runtime.

**Repository package:** Phase F authorization/store implementation is
package-tested at 506/506, but live Gemini API behavior and production host UI
integration remain unverified. Documentation and dependency reconciliation
are required before broader production-readiness claims.
