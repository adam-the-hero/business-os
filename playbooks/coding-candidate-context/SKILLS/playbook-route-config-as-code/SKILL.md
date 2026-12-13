---
name: playbook-route-config-as-code
description: Use when the change applies configuration to a live external system, such as Terraform, Kubernetes, cloud settings, an ERP or workflow configuration, where an apply mutates production.
---

# Configuration-as-code route

Paths are relative to the installed Coding playbook. Each step names its source in v6.11.

1. Keep and exercise any existing real harness (plan, apply with an expected hash, deletion refusal, secret blocking, append-only apply log). Risk tiers supplement it and do not replace it. Source: ROUTES/CONFIG_AS_CODE.md, opening paragraphs.
2. Establish the authorised target system, environment, scope and credentials through the protected mandate. State the intended observable target configuration, invariants, prohibited changes and expected read-back. Source: ROUTES/CONFIG_AS_CODE.md, Minimum safe cycle, item 1.
3. Generate a read-only plan or diff against the actual target. Freeze the plan hash and the expected target state, and confirm target identity. Source: ROUTES/CONFIG_AS_CODE.md, Minimum safe cycle, item 2.
4. Have an independent reviewer check the plan against policy and scope, looking at deletions, identity changes, privilege expansion, downtime and secret values. Use a separate DA and verifier for consequential changes. Source: ROUTES/CONFIG_AS_CODE.md, Minimum safe cycle, item 3.
5. Apply only through the trusted apply tool that enforces the exact expected hash. If the state changed, regenerate and re-review the plan; never force an apply past drift. Source: ROUTES/CONFIG_AS_CODE.md, Minimum safe cycle, item 4.
6. Read back the actual settings, compare them with the desired-state contract and approved plan, record an append-only audit entry and verify rollback where possible. Source: ROUTES/CONFIG_AS_CODE.md, Minimum safe cycle, item 5.
7. Where live apply is not authorised or cannot be guarded, continue plan work and flag APPLY_NOT_ENFORCED for that task. Source: ROUTES/CONFIG_AS_CODE.md, Minimum safe cycle, item 6.
8. A passing GitHub check does not prove a live change was applied. Keep the apply identity apart from the coding identity, and treat a change to the plan or apply guard as T1. Source: ROUTES/CONFIG_AS_CODE.md, Distinctions from application CI/CD.
9. Treat infrastructure upgrades, licence fees, storage and API metering as resource mutations and include cost deltas in the plan. Source: ROUTES/CONFIG_AS_CODE.md, Cost of live operational changes.
